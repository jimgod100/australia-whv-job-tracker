import { Search, SlidersHorizontal, X } from "lucide-react";
import {
  categories,
  eligibility,
  priorities,
  regions,
  statuses,
  suitability,
} from "@/lib/types";
import { Field } from "./fields";

export function JobFilters({
  filters,
  onChange,
}: {
  filters: Record<string, string>;
  onChange: (key: string, value: string) => void;
}) {
  const selects: [string, string, readonly string[]][] = [
    [
      "attention",
      "Review & follow-up",
      [
        "Previously reviewed",
        "Previously applied",
        "Previously rejected",
        "Follow-up this week",
        "Possibly expired",
      ],
    ],
    ["state", "State", ["SA", "WA", "NT", "QLD", "NSW", "VIC", "TAS", "ACT"]],
    ["region", "Region", regions],
    ["category", "Category", categories],
    [
      "source",
      "Source",
      [
        "SEEK",
        "Indeed",
        "Jora",
        "Facebook",
        "company career page",
        "email",
        "referral",
        "manual",
      ],
    ],
    ["specified_work_status", "Specified work", eligibility],
    ["march_2027_suitability", "March 2027 fit", suitability],
    ["priority", "Priority", priorities],
    ["status", "Application status", statuses],
  ];
  return (
    <div className="filters">
      {(filters.submitted === "true" || filters.offers === "true") && (
        <p className="muted">
          {filters.submitted === "true"
            ? "Showing all jobs with a recorded application date."
            : "Showing offers and accepted offers."}{" "}
          <button className="text-button" onClick={() => onChange("reset", "")}>
            Clear
          </button>
        </p>
      )}
      <div className="search-row">
        <label className="search-input">
          <Search size={18} />
          <input
            aria-label="Search jobs"
            placeholder="Search title, company or location…"
            value={filters.q ?? ""}
            onChange={(e) => onChange("q", e.target.value)}
          />
        </label>
        <label className="sort-control">
          Sort by{" "}
          <select
            aria-label="Sort jobs"
            value={filters.sort ?? "newest"}
            onChange={(e) => onChange("sort", e.target.value)}
          >
            <option value="newest">Newest discovered</option>
            <option value="oldest">Oldest discovered</option>
            <option value="priority">Priority</option>
            <option value="suitability">March suitability</option>
            <option value="applied">Date applied</option>
          </select>
        </label>
      </div>
      <details>
        <summary>
          <SlidersHorizontal size={16} />
          Filter opportunities{" "}
          <span>
            {Object.entries(filters).filter(
              ([k, v]) => v && !["q", "sort", "page"].includes(k),
            ).length || ""}
          </span>
        </summary>
        <div className="filter-grid">
          {selects.map(([key, label, options]) => (
            <Field label={label} key={key}>
              <select
                value={filters[key] ?? ""}
                onChange={(e) => onChange(key, e.target.value)}
              >
                <option value="">All</option>
                {options.map((v) => (
                  <option key={v}>{v}</option>
                ))}
              </select>
            </Field>
          ))}
          <Field label="WHV accepted">
            <select
              value={filters.whv_accepted ?? ""}
              onChange={(e) => onChange("whv_accepted", e.target.value)}
            >
              <option value="">All</option>
              <option value="yes">Yes</option>
              <option value="no">No</option>
              <option value="unknown">Unknown</option>
            </select>
          </Field>
          <Field label="Postcode">
            <input
              value={filters.postcode ?? ""}
              onChange={(e) => onChange("postcode", e.target.value)}
              maxLength={4}
            />
          </Field>
          {[
            ["posted_from", "Posted from"],
            ["posted_to", "Posted to"],
            ["discovered_from", "Discovered from"],
            ["discovered_to", "Discovered to"],
          ].map(([key, label]) => (
            <Field label={label} key={key}>
              <input
                type="date"
                value={filters[key] ?? ""}
                onChange={(e) => onChange(key, e.target.value)}
              />
            </Field>
          ))}
          <Field label="Archive">
            <select
              value={filters.archived ?? "false"}
              onChange={(e) => onChange("archived", e.target.value)}
            >
              <option value="false">Active jobs</option>
              <option value="true">Archived jobs</option>
            </select>
          </Field>
        </div>
        <button className="button small" onClick={() => onChange("reset", "")}>
          <X size={14} />
          Clear filters
        </button>
      </details>
    </div>
  );
}
