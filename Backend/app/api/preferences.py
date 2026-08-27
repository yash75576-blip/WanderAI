from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.preference import Preference
from app.models.user import User
from app.schemas.preference import PreferenceRead, PreferenceUpsert

router = APIRouter()


def _get_or_create_preference(db: Session, user_id: int) -> Preference:
    preference = db.query(Preference).filter(Preference.user_id == user_id).first()
    if preference is None:
        preference = Preference(user_id=user_id)
        db.add(preference)
        db.commit()
        db.refresh(preference)
    return preference


@router.get("", response_model=PreferenceRead)
def get_preferences(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Preference:
    return _get_or_create_preference(db, current_user.id)


@router.put("", response_model=PreferenceRead)
def update_preferences(
    payload: PreferenceUpsert,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Preference:
    preference = _get_or_create_preference(db, current_user.id)
    preference.preferred_categories = payload.preferred_categories
    preference.budget_min = payload.budget_min
    preference.budget_max = payload.budget_max
    preference.preferred_travel_type = payload.preferred_travel_type
    preference.preferred_locations = payload.preferred_locations
    preference.interests = payload.interests
    preference.age_group = payload.age_group
    preference.extra_data = payload.metadata
    db.add(preference)
    db.commit()
    db.refresh(preference)
    return preference
