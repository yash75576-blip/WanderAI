from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


InteractionType = Literal[
    "viewed_place",
    "liked_place",
    "disliked_place",
    "saved_place",
    "clicked_recommendation",
    "search",
]


class InteractionCreate(BaseModel):
    interaction_type: InteractionType
    place_id: str | None = Field(default=None, max_length=255)
    metadata: dict[str, Any] = Field(default_factory=dict)


class InteractionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    user_id: int
    interaction_type: str
    place_id: str | None
    metadata: dict[str, Any] = Field(default_factory=dict, validation_alias="extra_data", serialization_alias="metadata")
    created_at: datetime


class SavedPlaceCreate(BaseModel):
    place_id: str = Field(min_length=1, max_length=255)
    place_data: dict[str, Any] = Field(default_factory=dict)


class SavedPlaceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    place_id: str
    place_data: dict[str, Any]
    created_at: datetime
