"""Internal-only decision type. Public approval requests cannot claim the system actor."""

from typing import Literal

from pydantic import Field

from app.domain import Status
from app.schemas import InputModel


class SystemApprovalDecision(InputModel):
    revision: int = Field(ge=1)
    status: Status
    fields: dict[str, str | None] = Field(default_factory=dict, max_length=10)
    review_actor: Literal["system"] = "system"
    review_note: str = Field(min_length=1, max_length=1000)
    automation_rule: str = Field(pattern=r"^[a-z][a-z0-9_]{1,99}$")
    automation_version: Literal[1] = 1
