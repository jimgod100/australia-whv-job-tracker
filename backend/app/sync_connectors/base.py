from dataclasses import dataclass, field

from app.evidence_schemas import ExternalEventInput


@dataclass
class ProviderPage:
    events: list[ExternalEventInput] = field(default_factory=list)
    cursor: dict | None = None
    extra_counts: dict[str, int] = field(default_factory=dict)
