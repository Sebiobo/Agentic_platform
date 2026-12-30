from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from schemas.text import NO_NUL

ProjectStatus = Literal[
    "planning",
    "needs_clarification",
    "ready_for_approval",
    "approved",
    "generating",
    "preview_ready",
    "failed",
]


PlanItem = Annotated[str, Field(max_length=500)]


class PlannedFeature(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=500)
    priority: Literal["must_have", "nice_to_have"]


class PlannedPage(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    purpose: str = Field(min_length=1, max_length=300)
    features: list[PlanItem] = Field(default_factory=list, max_length=10)


class ProjectPlan(BaseModel):
    summary: str = Field(min_length=1, max_length=1000)
    target_users: str = Field(min_length=1, max_length=500)
    stack: Literal["react_vite_typescript"] = "react_vite_typescript"
    features: list[PlannedFeature] = Field(min_length=1, max_length=15)
    pages: list[PlannedPage] = Field(min_length=1, max_length=10)
    design_direction: str = Field(min_length=1, max_length=500)
    assumptions: list[PlanItem] = Field(default_factory=list, max_length=10)
    open_questions: list[PlanItem] = Field(default_factory=list, max_length=10)
    acceptance_criteria: list[PlanItem] = Field(min_length=1, max_length=20)


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    initial_prompt: str = Field(min_length=1, max_length=20000, pattern=NO_NUL)

    @field_validator("initial_prompt")
    @classmethod
    def validate_initial_prompt(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Initial prompt cannot be empty or whitespace.")
        return value


class ProjectRead(BaseModel):
    id: UUID
    title: str
    status: ProjectStatus
    plan: ProjectPlan | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
