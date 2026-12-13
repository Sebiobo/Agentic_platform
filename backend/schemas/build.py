from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from schemas.project import ProjectPlan

BuildStatus = Literal["queued", "running", "succeeded", "failed"]
BuildPhase = Literal["generating", "building", "reviewing"]


class BuildRead(BaseModel):
    id: UUID
    project_id: UUID
    attempt: int
    status: BuildStatus
    phase: BuildPhase | None
    plan_snapshot: ProjectPlan
    template_version: str
    error_code: str | None
    error_message: str | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
