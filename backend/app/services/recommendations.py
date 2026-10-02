"""Versioned recommendation contract; recommendation claims require import review."""

import json
from datetime import date
from typing import Literal, Protocol

from fastapi import HTTPException
from pydantic import Field, ValidationError

from app.domain import Eligibility
from app.schemas import InputModel, JobInput
from app.services.import_parser import extract, reject_constant


class Recommendation(JobInput):
    date_discovered: date
    discovered_by: Literal["chatgpt_daily_job_search"]


class RecommendationBatch(InputModel):
    schema_version: Literal["whv-recommendations-v1"]
    jobs: list[Recommendation] = Field(min_length=1, max_length=100)


class AuthenticatedRecommendationFeed(Protocol):
    """Future host-owned adapter. No public HTTP feed or localhost cloud callback."""

    def receive(self, *, authenticated_principal: str) -> RecommendationBatch: ...


def parse_recommendations(content: str) -> list[tuple[str, dict, list[str]]]:
    try:
        batch = RecommendationBatch.model_validate(
            json.loads(content, parse_constant=reject_constant)
        )
    except (ValueError, RecursionError, ValidationError):
        raise HTTPException(
            422,
            "Use whv-recommendations-v1 with 1–100 valid job objects, date_discovered and discovered_by",
        ) from None
    results = []
    for recommendation in batch.jobs:
        original = recommendation.model_dump_json(exclude_unset=True)
        values = recommendation.model_dump(mode="json", exclude_unset=True)
        values.pop("discovered_by")
        fields, warnings = extract(values, original)
        fields["source"] = "ChatGPT Daily Search"
        fields["specified_work_status"] = Eligibility.UNCLEAR
        fields["specified_work_reason"] = (
            "Recommendation imported for review; no legal eligibility assessment verified."
        )
        warnings.append(
            "ChatGPT recommendation: verify the source, availability and evidence before importing."
        )
        results.append((original, fields, warnings))
    return results
