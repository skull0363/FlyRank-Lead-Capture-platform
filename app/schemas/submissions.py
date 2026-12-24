from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

FieldName = Annotated[str, StringConstraints(max_length=40)]
FieldValue = Annotated[str, StringConstraints(max_length=5_000)]


class SubmissionIn(BaseModel):
    """The *shape* of a submission. Whether it fits the widget is checked in the service."""

    model_config = ConfigDict(extra="forbid")

    data: dict[FieldName, FieldValue] = Field(max_length=30)  # strings only: no nesting
    hp: str | None = Field(default=None, max_length=200)      # honeypot (Part 4.4)
    elapsed_ms: int | None = Field(default=None, ge=0)        # time trap (Part 4.4)


class SubmissionCreated(BaseModel):
    id: str
    status: str = "received"
