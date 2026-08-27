from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PreferenceBase(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    preferred_categories: list[str] = Field(default_factory=list)
    budget_min: int | None = Field(default=None, ge=0)
    budget_max: int | None = Field(default=None, ge=0)
    preferred_travel_type: str | None = Field(default=None, max_length=120)
    preferred_locations: list[str] = Field(default_factory=list)
    interests: list[str] = Field(default_factory=list)
    age_group: str | None = Field(default=None, max_length=50)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_budget_range(self) -> "PreferenceBase":
        if self.budget_min is not None and self.budget_max is not None and self.budget_min > self.budget_max:
            raise ValueError("budget_min cannot be greater than budget_max")
        return self


class PreferenceUpsert(PreferenceBase):
    pass


class PreferenceRead(PreferenceBase):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    user_id: int
    metadata: dict[str, Any] = Field(default_factory=dict, validation_alias="extra_data", serialization_alias="metadata")
    created_at: datetime
    updated_at: datetime
