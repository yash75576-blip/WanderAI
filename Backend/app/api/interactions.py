from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.interaction import Interaction
from app.models.user import User
from app.schemas.interaction import InteractionCreate, InteractionRead

router = APIRouter()


@router.post("", response_model=InteractionRead, status_code=status.HTTP_201_CREATED)
def create_interaction(
    payload: InteractionCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Interaction:
    interaction = Interaction(
        user_id=current_user.id,
        interaction_type=payload.interaction_type,
        place_id=payload.place_id,
        extra_data=payload.metadata,
    )
    db.add(interaction)
    db.commit()
    db.refresh(interaction)
    return interaction
