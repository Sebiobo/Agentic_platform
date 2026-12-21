from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

ProjectStatus = Literal[
    "planning",
    "needs_clarification",
    "ready_for_approval",
    "approved",
    "generating",
    "preview_ready",
    "failed",
]


class PlannedFeature(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=500)
    priority: Literal["must_have", "nice_to_have"]


class PlannedPage(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    purpose: str = Field(min_length=1, max_length=300)
    features: list[str] = Field(default_factory=list, max_length=10)


class ProjectPlan(BaseModel):
    summary: str = Field(min_length=1, max_length=1000)
    target_users: str = Field(min_length=1, max_length=500)
    stack: Literal["react_vite_typescript"] = "react_vite_typescript"
    features: list[PlannedFeature] = Field(min_length=1, max_length=15)
    pages: list[PlannedPage] = Field(min_length=1, max_length=10)
    design_direction: str = Field(min_length=1, max_length=500)
    assumptions: list[str] = Field(default_factory=list, max_length=10)
    open_questions: list[str] = Field(default_factory=list, max_length=10)
    acceptance_criteria: list[str] = Field(min_length=1, max_length=20)


class ProjectCreate(BaseModel):
    initial_prompt: str = Field(min_length=1, max_length=20000)


class ProjectRead(BaseModel):
    id: UUID
    title: str
    status: ProjectStatus
    plan: ProjectPlan | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

    