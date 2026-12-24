from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from app.services.origins import normalize_origin

FIELD_NAME_PATTERN = r"^[a-z][a-z0-9_]{0,39}$"


class FieldSpec(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=FIELD_NAME_PATTERN)
    label: str = Field(min_length=1, max_length=80)
    type: Literal["text", "email", "textarea"]
    required: bool = False


class DisplayOptions(BaseModel):
    model_config = ConfigDict(extra="forbid")

    theme: Literal["light", "dark"] = "light"
    success_message: str = Field(default="Thanks! We'll be in touch.", min_length=1, max_length=200)


def _allowed_origin(value: str) -> str:
    return normalize_origin(value, allow_wildcard=True)


AllowedOrigin = Annotated[str, AfterValidator(_allowed_origin)]


class WidgetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["signup", "cta", "popover"]
    title: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    fields: list[FieldSpec] = Field(min_length=1, max_length=20)
    button_text: str = Field(default="Submit", min_length=1, max_length=60)
    display_options: DisplayOptions = Field(default_factory=DisplayOptions)
    allowed_origins: list[AllowedOrigin] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def check_fields_and_origins(self):
        names = [f.name for f in self.fields]
        duplicates = sorted({n for n in names if names.count(n) > 1})
        if duplicates:
            raise ValueError(f"Field names must be unique; duplicated: {', '.join(duplicates)}")
        # Keep the owner's order, drop exact duplicates after normalisation.
        self.allowed_origins = list(dict.fromkeys(self.allowed_origins))
        return self


class WidgetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    type: str
    title: str
    description: str | None
    fields: list[FieldSpec]
    button_text: str
    display_options: DisplayOptions
    allowed_origins: list[str]
    public_key: str
    version: int
    snippet: str
    leads: int = 0
    created_at: datetime
    updated_at: datetime
