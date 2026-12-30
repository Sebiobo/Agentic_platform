from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from schemas.project import ProjectPlan

BuildStatus = Literal["queued", "running", "succeeded", "failed"]
BuildPhase = Literal["generating", "building", "reviewing"]
BuildKind = Literal["build", "edit"]


class BuildEditCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instruction: str = Field(min_length=1, max_length=4000)

    @field_validator("instruction")
    @classmethod
    def validate_instruction(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Edit instruction cannot be empty or whitespace.")
        return value.strip()


class BuildRead(BaseModel):
    id: UUID
    project_id: UUID
    attempt: int
    kind: BuildKind
    edit_instruction: str | None
    parent_build_id: UUID | None
    status: BuildStatus
    phase: BuildPhase | None
    plan_snapshot: ProjectPlan
    template_version: str
    error_code: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
