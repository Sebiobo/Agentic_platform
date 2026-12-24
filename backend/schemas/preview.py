from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class PreviewRead(BaseModel):
    project_id: UUID
    state: Literal["running", "stopped"]
    url: str | None
    container_name: str
    image_tag: str | None

    model_config = ConfigDict(from_attributes=True)
