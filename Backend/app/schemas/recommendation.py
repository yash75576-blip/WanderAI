from typing import Any

from pydantic import BaseModel, Field


class RecommendationRequest(BaseModel):
    query: str | None = Field(default=None, max_length=500)
    filters: dict[str, Any] = Field(default_factory=dict)
    context: dict[str, Any] = Field(default_factory=dict)


class RecommendationResponse(BaseModel):
    recommendations: list[dict[str, Any]]
