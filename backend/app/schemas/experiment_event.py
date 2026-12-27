
from datetime import datetime

from pydantic import Field

from backend.app.schemas.base import SchemaBase


class ExperimentEventCreate(SchemaBase):
    event_type: str = Field(
        min_length=3,
        max_length=50,
    )

    message: str | None = Field(
        default=None,
        max_length=500,
    )


class ExperimentEventRead(SchemaBase):
    id: int
    experiment_id: int
    event_type: str
    message: str | None
    created_at: datetime
