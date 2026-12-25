from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.interaction import Interaction
from app.models.preference import Preference
from app.models.user import User
from app.recommender.catalog import get_catalog
from app.recommender.engine import Profile, Recommender, to_payload
from app.schemas.preference import PreferenceRead
from app.schemas.recommendation import RecommendationRequest, RecommendationResponse

router = APIRouter()


def load_profile(db: Session, current_user: User) -> Profile:
    preference = db.query(Preference).filter(Preference.user_id == current_user.id).first()
    recent = (
        db.query(Interaction.interaction_type, Interaction.place_id)
        .filter(Interaction.user_id == current_user.id, Interaction.place_id.is_not(None))
        .order_by(Interaction.created_at.desc(), Interaction.id.desc())
        .limit(200)
        .all()
    )
    return Profile.from_app(
        PreferenceRead.model_validate(preference).model_dump() if preference else None,
        [(event, place_id) for event, place_id in reversed(recent)],
    )


@router.post("", response_model=RecommendationResponse)
def recommend_places(
    payload: RecommendationRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> RecommendationResponse:
    profile = load_profile(db, current_user)
    try:
        engine = Recommender(get_catalog(settings.catalog_db_path))
    except FileNotFoundError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="Travel dataset is missing") from exc
    ranked = engine.recommend(payload.query, payload.filters, profile)
    return RecommendationResponse(recommendations=[to_payload(entry, n) for n, entry in enumerate(ranked)])
