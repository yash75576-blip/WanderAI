from typing import Any

import httpx
from fastapi import HTTPException, status
from pydantic import ValidationError

from app.core.config import settings
from app.schemas.recommendation import MLRecommendationPayload, RecommendationResponse


MOCK_RECOMMENDATIONS = [
    {
        "id": "mock-goa-001",
        "name": "Peaceful Beach Villa Retreat",
        "city": "Goa",
        "region": "West India",
        "category": "Relaxation",
        "rating": 4.8,
        "cost": 12000,
        "description": "A serene stay near quiet beaches, built for slow mornings and sunset walks.",
        "image": "https://images.unsplash.com/photo-1590523265585-243f139fb28c?q=80&w=600&auto=format&fit=crop",
        "latitude": 15.2993,
        "longitude": 74.124,
        "matchReasons": [
            {"type": "mock", "text": "Returned by mock ML mode for local development"}
        ],
    },
    {
        "id": "mock-manali-001",
        "name": "Mountain View Homestay",
        "city": "Manali",
        "region": "North India",
        "category": "Adventure",
        "rating": 4.6,
        "cost": 8500,
        "description": "A cozy base for Himalayan views, short hikes, and cool-weather downtime.",
        "image": "https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?q=80&w=600&auto=format&fit=crop",
        "latitude": 32.2432,
        "longitude": 77.1892,
        "matchReasons": [
            {"type": "mock", "text": "Sample recommendation until the ML service is connected"}
        ],
    },
]


def _normalize_ml_response(data: Any, source: str) -> RecommendationResponse:
    if isinstance(data, list):
        data = {"recommendations": data}
    if not isinstance(data, dict) or not isinstance(data.get("recommendations"), list):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Malformed response from ML service",
        )
    try:
        return RecommendationResponse(recommendations=data["recommendations"], source=source)
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="ML service response failed validation",
        ) from exc


async def get_recommendations_from_ml(payload: MLRecommendationPayload) -> RecommendationResponse:
    if settings.ml_mock_mode:
        return RecommendationResponse(recommendations=MOCK_RECOMMENDATIONS, source="mock")

    try:
        async with httpx.AsyncClient(timeout=settings.ml_timeout_seconds) as client:
            response = await client.post(settings.ml_service_url, json=payload.model_dump(mode="json"))
            response.raise_for_status()
    except httpx.TimeoutException as exc:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail="ML service timed out",
        ) from exc
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"ML service returned status {exc.response.status_code}",
        ) from exc
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML service unavailable",
        ) from exc

    return _normalize_ml_response(response.json(), source="ml_service")
