import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from uuid_utils.compat import uuid7

from db.base import Base

if TYPE_CHECKING:
    from models.project import Project


class Build(Base):
    """A single build attempt for a project.

    Kind is "build" (from the plan) or "edit" (chat instruction applied
    to the previous good build, see parent_build_id).
    Status lifecycle: queued -> running -> succeeded | failed.
    Phase is optional progress reporting: generating / building / reviewing.
    """

    __tablename__ = "builds"
    __table_args__ = (
        UniqueConstraint(
            "project_id",
            "attempt",
            name="uq_builds_project_id_attempt",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid7)
    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    attempt: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(
        String(20), nullable=False, default="build", server_default="build"
    )
    edit_instruction: Mapped[str | None] = mapped_column(Text, nullable=True)
    parent_build_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("builds.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(
        String(20),
        default="queued",
        server_default="queued",
    )
    phase: Mapped[str | None] = mapped_column(String(20), nullable=True)
    plan_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)
    template_version: Mapped[str] = mapped_column(String(50), nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    project: Mapped["Project"] = relationship(lazy="selectin")
