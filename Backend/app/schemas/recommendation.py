from typing import Any

from pydantic import BaseModel, Field

from app.schemas.preference import PreferenceRead


class RecommendationRequest(BaseModel):
    query: str | None = Field(default=None, max_length=500)
    filters: dict[str, Any] = Field(default_factory=dict)
    context: dict[str, Any] = Field(default_factory=dict)


class RecommendationResponse(BaseModel):
    recommendations: list[dict[str, Any]]
    source: str


class MLRecommendationPayload(BaseModel):
    user_id: int
    preferences: PreferenceRead | None
    query: str | None
    filters: dict[str, Any]
    context: dict[str, Any]
    history: list[tuple[str, str]] = Field(default_factory=list)  # (event, place id), oldest first
