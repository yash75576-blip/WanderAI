from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.interaction import Interaction
from app.models.preference import Preference
from app.models.user import User
from app.schemas.preference import PreferenceRead
from app.schemas.recommendation import MLRecommendationPayload, RecommendationRequest, RecommendationResponse
from app.services.ml_service import get_recommendations_from_ml

router = APIRouter()


@router.post("", response_model=RecommendationResponse)
async def recommend_places(
    payload: RecommendationRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> RecommendationResponse:
    preference = db.query(Preference).filter(Preference.user_id == current_user.id).first()
    recent = (
        db.query(Interaction.interaction_type, Interaction.place_id)
        .filter(Interaction.user_id == current_user.id, Interaction.place_id.is_not(None))
        .order_by(Interaction.created_at.desc(), Interaction.id.desc())
        .limit(200)
        .all()
    )
    ml_payload = MLRecommendationPayload(
        user_id=current_user.id,
        preferences=PreferenceRead.model_validate(preference) if preference else None,
        query=payload.query,
        filters=payload.filters,
        context=payload.context,
        history=[(event, place_id) for event, place_id in reversed(recent)],
    )
    return await get_recommendations_from_ml(ml_payload)
