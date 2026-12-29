"""Bounded, inert external evidence. Incoming content never executes instructions."""

from datetime import date, datetime
from email.utils import parseaddr
from html.parser import HTMLParser
from typing import Literal

from pydantic import Field, field_validator, model_validator

from app.domain import Status
from app.schemas import InputModel, safe_url

Provider = Literal[
    "gmail", "seek", "indeed", "backpacker_jobboard", "company_site", "chatgpt", "manual"
]
ReviewStatus = Literal["pending", "approved", "dismissed", "needs_match", "needs_review"]
SourceType = Literal[
    "sent_email",
    "received_email",
    "platform_application",
    "platform_status",
    "job_recommendation",
    "employer_reply",
    "interview_invitation",
    "rejection",
    "offer",
    "application_confirmation",
    "request_for_information",
    "uncertain",
]


class PlainText(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.hidden = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style"}:
            self.hidden += 1
        elif tag in {"br", "p", "div", "li"}:
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"} and self.hidden:
            self.hidden -= 1

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.parts.append(data)


def plain_text(value: str) -> str:
    parser = PlainText()
    parser.feed(value)
    return " ".join("".join(parser.parts).split())


class EventMetadata(InputModel):
    company: str | None = Field(default=None, max_length=200)
    title: str | None = Field(default=None, max_length=250)
    location: str | None = Field(default=None, max_length=200)
    external_job_id: str | None = Field(default=None, max_length=200)
    platform_status: str | None = Field(default=None, max_length=200)
    platform_application_id: str | None = Field(default=None, max_length=200)
    application_date: date | None = None
    attachment_filenames: list[str] = Field(default_factory=list, max_length=20)

    @field_validator(
        "company",
        "title",
        "location",
        "external_job_id",
        "platform_status",
        "platform_application_id",
    )
    @classmethod
    def inert_metadata(cls, value: str | None) -> str | None:
        return plain_text(value) if value else value

    @field_validator("attachment_filenames")
    @classmethod
    def filenames(cls, values: list[str]) -> list[str]:
        if any(len(value) > 250 for value in values):
            raise ValueError("Attachment filename exceeds 250 characters")
        return [plain_text(value) for value in values]


class ExternalEventInput(InputModel):
    provider: Provider
    provider_event_id: str = Field(min_length=1, max_length=250)
    provider_thread_id: str | None = Field(default=None, max_length=250)
    source_type: SourceType = "uncertain"
    direction: Literal["incoming", "outgoing", "platform", "recommendation"]
    source_url: str | None = None
    sender: str | None = Field(default=None, max_length=500)
    recipients: list[str] = Field(default_factory=list, max_length=20)
    subject: str = Field(default="", max_length=500)
    occurred_at: datetime | None = None
    raw_metadata: EventMetadata = Field(default_factory=EventMetadata)
    evidence_excerpt: str = Field(default="", max_length=4000)

    _url = field_validator("source_url")(safe_url)
    _plain = field_validator("subject", "evidence_excerpt")(plain_text)

    @field_validator("provider_event_id", "provider_thread_id")
    @classmethod
    def identifier(cls, value: str | None) -> str | None:
        if value and any(ord(char) < 32 or char in "<>" for char in value):
            raise ValueError("Evidence identifiers must be plain text without markup or controls")
        return value

    @field_validator("sender")
    @classmethod
    def sender_address(cls, value: str | None) -> str | None:
        return (
            parseaddr(value)[1] if value and "@" in value else plain_text(value) if value else value
        )

    @field_validator("recipients")
    @classmethod
    def addresses(cls, values: list[str]) -> list[str]:
        if any(len(value) > 500 for value in values):
            raise ValueError("Recipient exceeds 500 characters")
        return [parseaddr(value)[1] if "@" in value else plain_text(value) for value in values]

    @field_validator("occurred_at")
    @classmethod
    def timezone(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.utcoffset() is None:
            raise ValueError("Evidence timestamps must include a timezone")
        return value


class EventBatch(InputModel):
    events: list[ExternalEventInput] = Field(min_length=1, max_length=100)


class ReviewDecision(InputModel):
    revision: int = Field(ge=1)


class MatchDecision(ReviewDecision):
    job_id: str = Field(min_length=1, max_length=36)


class ApprovalDecision(ReviewDecision):
    # Explicit status is required: reviewing a proposal is not implicit acceptance.
    status: Status
    fields: dict[str, str | None] = Field(default_factory=dict, max_length=10)
    review_actor: Literal["user", "delegated_agent"] = "user"
    review_note: str | None = Field(default=None, max_length=1000)

    _plain_note = field_validator("review_note")(
        lambda value: plain_text(value) if value else value
    )

    @model_validator(mode="after")
    def delegation_context(self) -> "ApprovalDecision":
        if self.review_actor == "delegated_agent" and not self.review_note:
            raise ValueError("Delegated-agent approval requires an explicit authorization note")
        return self


class BatchApproval(InputModel):
    decisions: dict[str, ApprovalDecision] = Field(min_length=1, max_length=50)
