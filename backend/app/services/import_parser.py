"""Conservative, offline extraction. Unknown facts stay absent until review."""

import csv
import io
import json
import re
from typing import Any

from fastapi import HTTPException

from app.schemas import JobInput, safe_url

ALIASES = {
    "job_title": "title",
    "position": "title",
    "employer": "company",
    "company_name": "company",
    "url": "source_url",
    "job_url": "source_url",
    "posted": "date_posted",
    "start": "start_date",
    "closing": "closing_date",
    "advertisement": "description",
    "job_description": "description",
}
BOOL_FIELDS = {
    "whv_accepted",
    "accommodation_available",
    "transport_required",
    "own_vehicle_required",
    "drivers_licence_required",
    "archived",
    "is_demo",
}


def key_name(value: str) -> str:
    key = re.sub(r"[\s-]+", "_", value.strip().casefold())
    return ALIASES.get(key, key)


def reject_constant(value: str) -> None:
    raise ValueError(f"Non-finite JSON number {value} is not supported")


def extract(values: dict[str, Any], original: str) -> tuple[dict, list[str]]:
    candidate: dict[str, Any] = {}
    warnings: list[str] = []
    for label, value in values.items():
        key = key_name(label)
        if key not in JobInput.model_fields or key == "raw_advertisement":
            if value not in (None, "", [], {}):
                warnings.append(f"Unmapped field '{label}' retained in original only.")
            continue
        if value in (None, ""):
            continue
        if isinstance(value, (dict, list)):
            warnings.append(f"Non-scalar {key} retained in original; enter a single value.")
            continue
        if key in candidate and candidate[key] != value:
            warnings.append(f"Conflicting values for {key}; verify original.")
            continue
        if isinstance(value, str):
            value = value.strip()
        if key in BOOL_FIELDS and isinstance(value, str):
            if value.casefold() in {"true", "yes", "1"}:
                value = True
            elif value.casefold() in {"false", "no", "0"}:
                value = False
            elif value.casefold() in {"unknown", "unspecified"}:
                value = None
        candidate[key] = value
    # Preserve claims in the source, but require a fresh, deliberate assessment.
    for key in (
        "specified_work_status",
        "specified_work_reason",
        "specified_work_source",
        "assessed_at",
        "march_2027_suitability",
        "march_2027_reason",
    ):
        if key in candidate:
            warnings.append(f"Imported {key} is an unverified claim retained in original.")
            del candidate[key]
    if candidate.get("whv_accepted") is not None and not candidate.get("whv_evidence"):
        warnings.append("WHV claim has no evidence; acceptance remains unknown.")
        candidate.pop("whv_accepted")
    candidate["raw_advertisement"] = original
    candidate.setdefault("description", original)
    return candidate, warnings


def parse_text(text: str) -> tuple[dict, list[str]]:
    values: dict[str, Any] = {}
    conflicts: list[str] = []
    for line in text.splitlines():
        if ":" not in line:
            continue
        label, value = line.split(":", 1)
        key = key_name(label)
        if key not in JobInput.model_fields:
            continue
        if key in values and values[key] != value.strip():
            conflicts.append(f"Conflicting values for {key}; verify original.")
        else:
            values[key] = value.strip()
    urls = re.findall(r"https?://[^\s<>]+", text)
    if "source_url" not in values and len(urls) == 1:
        values["source_url"] = urls[0]
    candidate, warnings = extract(values, text)
    return candidate, warnings + conflicts


def parse_input(format: str, content: str) -> list[tuple[str, dict, list[str]]]:
    if not content.strip():
        raise HTTPException(422, "Provide an advertisement, URL or export")
    rows: list[tuple[str, dict, list[str]]] = []
    try:
        if format == "url":
            safe_url(content.strip())
            rows.append(
                (
                    content,
                    {"source_url": content.strip(), "raw_advertisement": content},
                    ["URL saved without fetching. Paste the advertisement or enter its facts."],
                )
            )
        elif format == "text":
            for block in re.split(r"(?m)^\s*---+\s*$", content):
                if block.strip():
                    candidate, warnings = parse_text(block)
                    rows.append((block, candidate, warnings))
        elif format == "csv":
            reader = csv.DictReader(io.StringIO(content.lstrip("\ufeff")), strict=True)
            headers = reader.fieldnames or []
            normalized = [key_name(h) for h in headers]
            if (
                not headers
                or any(not h for h in normalized)
                or len(set(normalized)) != len(headers)
            ):
                raise ValueError("CSV needs unique, nonempty column names (including aliases)")
            if not set(normalized).intersection(JobInput.model_fields):
                raise ValueError("CSV has no recognised job columns")
            for row in reader:
                if None in row or any(v is None for v in row.values()):
                    raise ValueError("CSV row has a different number of columns than its header")
                original = json.dumps(row, ensure_ascii=False)
                candidate, warnings = extract(row, original)
                rows.append((original, candidate, warnings))
        else:
            payload = json.loads(content, parse_constant=reject_constant)
            if isinstance(payload, dict):
                payload = payload.get(
                    "jobs", payload.get("items", payload.get("records", [payload]))
                )
            if not isinstance(payload, list) or not all(isinstance(row, dict) for row in payload):
                raise ValueError("JSON must contain job objects, or a jobs/items/records array")
            for row in payload:
                original = json.dumps(row, ensure_ascii=False)
                candidate, warnings = extract(row, original)
                rows.append((original, candidate, warnings))
    except (ValueError, csv.Error, RecursionError) as exc:
        raise HTTPException(422, f"Invalid {format} input: {exc}") from exc
    if not 1 <= len(rows) <= 100:
        raise HTTPException(422, "Import between 1 and 100 advertisements per batch")
    if any(len(original) > 100_000 for original, _, _ in rows):
        raise HTTPException(422, "Each advertisement must be at most 100,000 characters")
    return rows
