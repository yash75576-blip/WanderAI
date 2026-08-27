from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.saved_place import SavedPlace
from app.models.user import User
from app.schemas.interaction import SavedPlaceCreate, SavedPlaceRead

router = APIRouter()


@router.post("", response_model=SavedPlaceRead, status_code=status.HTTP_201_CREATED)
def save_place(
    payload: SavedPlaceCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> SavedPlace:
    existing = (
        db.query(SavedPlace)
        .filter(SavedPlace.user_id == current_user.id, SavedPlace.place_id == payload.place_id)
        .first()
    )
    if existing:
        return existing

    saved_place = SavedPlace(user_id=current_user.id, place_id=payload.place_id, place_data=payload.place_data)
    db.add(saved_place)
    db.commit()
    db.refresh(saved_place)
    return saved_place


@router.get("", response_model=list[SavedPlaceRead])
def list_saved_places(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> list[SavedPlace]:
    return (
        db.query(SavedPlace)
        .filter(SavedPlace.user_id == current_user.id)
        .order_by(SavedPlace.created_at.desc())
        .all()
    )


@router.delete("/{place_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_saved_place(
    place_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    saved_place = (
        db.query(SavedPlace)
        .filter(SavedPlace.user_id == current_user.id, SavedPlace.place_id == place_id)
        .first()
    )
    if saved_place is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved place not found")
    db.delete(saved_place)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
