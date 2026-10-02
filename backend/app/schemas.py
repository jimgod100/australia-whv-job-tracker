from datetime import date
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain import Eligibility, Priority, Status, Suitability


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, allow_inf_nan=False)


def safe_url(value: str | None) -> str | None:
    if not value:
        return None
    if not isinstance(value, str) or any(char.isspace() or ord(char) < 32 for char in value):
        raise ValueError("URL must be text without whitespace or control characters")
    parsed = urlsplit(value)
    _ = parsed.port
    if (
        parsed.scheme not in ("https", "http")
        or not parsed.hostname
        or parsed.username
        or parsed.password
    ):
        raise ValueError("Use an http(s) URL without embedded credentials")
    if len(value) > 2048:
        raise ValueError("URL too long")
    return value


class JobInput(InputModel):
    title: str = Field(min_length=1, max_length=250)
    company: str = Field(min_length=1, max_length=200)
    location: str = Field(min_length=1, max_length=200)
    region: str = Field(default="", max_length=100)
    suburb: str | None = Field(default=None, max_length=100)
    state: str = Field(default="SA", pattern="^(SA|WA|NT|QLD|NSW|VIC|TAS|ACT|Unknown)$")
    postcode: str | None = Field(default=None, pattern=r"^\d{4}$")
    country: str = Field(default="Australia", max_length=100)
    source: str = Field(default="manual", min_length=1, max_length=100)
    source_url: str | None = None
    external_job_id: str | None = Field(default=None, max_length=200)
    employment_type: str | None = Field(default=None, max_length=100)
    category: str = Field(default="Other", max_length=100)
    salary_text: str | None = Field(default=None, max_length=200)
    salary_min: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    salary_max: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    salary_period: Literal["hour", "day", "week", "year"] | None = None
    description: str = Field(default="", max_length=100000)
    raw_advertisement: str = Field(default="", max_length=100000)
    date_posted: date | None = None
    date_discovered: date = Field(default_factory=date.today)
    closing_date: date | None = None
    start_date: date | None = None
    accommodation_available: bool | None = None
    transport_required: bool | None = None
    own_vehicle_required: bool | None = None
    drivers_licence_required: bool | None = None
    whv_accepted: bool | None = None
    whv_evidence: str = Field(default="", max_length=10000)
    visa_subclass: Literal["417", "462", "Unknown"] = "Unknown"
    specified_work_status: Eligibility = Eligibility.UNCLEAR
    specified_work_reason: str = Field(
        default="Duties, visa subclass and postcode need verification.",
        min_length=1,
        max_length=10000,
    )
    specified_work_source: str = Field(default="", max_length=10000)
    assessed_at: date | None = None
    march_2027_suitability: Suitability = Suitability.UNKNOWN
    march_2027_reason: str = Field(
        default="No verified commencement information.", min_length=1, max_length=10000
    )
    priority: Priority = Priority.MEDIUM
    notes: str = Field(default="", max_length=50000)
    is_demo: bool = False
    archived: bool = False

    _url = field_validator("source_url")(safe_url)

    @model_validator(mode="after")
    def evidence_required(self) -> "JobInput":
        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_min > self.salary_max
        ):
            raise ValueError("salary_min cannot exceed salary_max")
        if self.specified_work_status in (Eligibility.CONFIRMED, Eligibility.LIKELY):
            if not self.specified_work_source:
                raise ValueError("Eligible assessments need an evidence source")
        if self.specified_work_status == Eligibility.CONFIRMED:
            if self.visa_subclass == "Unknown" or not self.postcode or not self.assessed_at:
                raise ValueError("Confirmation needs visa subclass, postcode and assessment date")
        if self.whv_accepted is not None and not self.whv_evidence:
            raise ValueError("WHV decisions need evidence")
        return self


class ApplicationInput(InputModel):
    status: Status = Status.NEW
    applied_at: date | None = None
    application_method: str | None = Field(default=None, max_length=100)
    resume_version: str | None = Field(default=None, max_length=200)
    cover_letter_version: str | None = Field(default=None, max_length=200)
    follow_up_date: date | None = None
    response_date: date | None = None
    rejection_date: date | None = None
    interview_date: date | None = None
    offer_date: date | None = None
    notes: str = Field(default="", max_length=50000)


class ApplicationCreate(ApplicationInput):
    job_id: str


class EvidenceInput(InputModel):
    source: str = Field(default="manual", min_length=1, max_length=100)
    url: str | None = None
    external_job_id: str | None = Field(default=None, max_length=200)
    raw_text: str = Field(default="", max_length=100000)
    _url = field_validator("url")(safe_url)


class CompanyInput(InputModel):
    name: str = Field(min_length=1, max_length=200)
    website: str | None = None
    careers_url: str | None = None
    industry: str | None = Field(default=None, max_length=100)
    location: str | None = Field(default=None, max_length=200)
    notes: str = Field(default="", max_length=50000)
    _urls = field_validator("website", "careers_url")(safe_url)


class DocumentInput(InputModel):
    kind: Literal["Resume", "Cover letter"]
    name: str = Field(min_length=1, max_length=200)
    filename: str = Field(min_length=1, max_length=250)
    notes: str = Field(default="", max_length=10000)


class MergeInput(InputModel):
    keep_job_id: str


class JobFilters(InputModel):
    attention: (
        Literal[
            "Previously reviewed",
            "Previously applied",
            "Previously rejected",
            "Follow-up this week",
            "Possibly expired",
        ]
        | None
    ) = None
    q: str = Field(default="", max_length=200)
    state: str | None = None
    region: str | None = None
    postcode: str | None = None
    category: str | None = None
    source: str | None = None
    whv_accepted: Literal["yes", "no", "unknown"] | None = None
    specified_work_status: Eligibility | None = None
    march_2027_suitability: Suitability | None = None
    priority: Priority | None = None
    status: Status | None = None
    submitted: bool = False
    offers: bool = False
    posted_from: date | None = None
    posted_to: date | None = None
    discovered_from: date | None = None
    discovered_to: date | None = None
    sort: Literal["newest", "oldest", "priority", "suitability", "applied"] = "newest"
    archived: bool = False
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
