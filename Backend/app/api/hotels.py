from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.deps import get_current_user
from app.core.config import settings
from app.models.user import User
from app.recommender.catalog import get_catalog
from app.recommender.reviews import hotel_insights

router = APIRouter()


@router.get("/{hotel_id}/reviews")
def read_review_insights(hotel_id: str, current_user: Annotated[User, Depends(get_current_user)]) -> dict[str, Any]:
    insights = hotel_insights(get_catalog(settings.catalog_db_path), hotel_id)
    if insights is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="No reviews for this hotel")
    return insights
