from typing import Protocol

from app.schemas import JobInput


class IngestionAdapter(Protocol):
    """Future feeds parse supplied content; network retrieval is an explicit adapter concern."""

    def parse(self, payload: dict[str, object]) -> JobInput: ...


class ManualIngestion:
    def parse(self, payload: dict[str, object]) -> JobInput:
        return JobInput.model_validate(payload)


class EmailStatusEvent(Protocol):
    external_message_id: str
    application_id: str
    proposed_status: str
    evidence: str


class EmailSyncAdapter(Protocol):
    """Future provider must deduplicate message IDs and stage uncertain matches for review."""

    def fetch_events(self, cursor: str | None) -> tuple[list[EmailStatusEvent], str | None]: ...
