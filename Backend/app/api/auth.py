import secrets
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.core.google import GoogleUnavailable, InvalidGoogleToken, verify_google_token
from app.core.security import create_access_token, hash_password, verify_password
from app.models.interaction import Interaction
from app.models.preference import Preference
from app.models.user import User
from app.recommender.catalog import get_catalog
from app.schemas.auth import GoogleRequest, LoginRequest, RegisterRequest, TokenResponse
from app.schemas.user import UserRead

router = APIRouter()

DEMO_DOMAIN = "demo.wanderai.example.com"
DEMO_HISTORY = ["Pondicherry", "Alleppey", "Munnar"]


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Annotated[Session, Depends(get_db)]) -> TokenResponse:
    existing = db.scalar(select(User).where(User.email == payload.email.lower()))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")

    user = User(
        name=payload.name.strip(),
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
    )
    db.add(user)
    db.flush()
    db.add(Preference(user_id=user.id))
    db.commit()
    db.refresh(user)

    return TokenResponse(access_token=create_access_token(str(user.id)), user=UserRead.model_validate(user))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Annotated[Session, Depends(get_db)]) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")

    return TokenResponse(access_token=create_access_token(str(user.id)), user=UserRead.model_validate(user))


@router.get("/google")
def google_settings() -> dict[str, str | None]:
    """The public client ID for the sign-in button, or null when Google sign-in is not set up."""
    return {"client_id": settings.google_client_id or None}


@router.post("/google", response_model=TokenResponse)
def google(payload: GoogleRequest, db: Annotated[Session, Depends(get_db)]) -> TokenResponse:
    """Signs in with Google, creating the account on first use."""
    try:
        account = verify_google_token(payload.credential)
    except GoogleUnavailable as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except InvalidGoogleToken as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc

    user = db.scalar(select(User).where(User.google_id == account.id))
    if user is None:
        user = db.scalar(select(User).where(User.email == account.email))
        if user is None:
            user = User(name=account.name, email=account.email, google_id=account.id)
            db.add(user)
            user.preference = Preference()
        elif user.google_id:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="This email belongs to an account with a different Google sign-in")
        else:
            # Email sign-up does not confirm addresses, so someone else may have registered this one first.
            # Joining the accounts without the password would let that person into the Google user's account.
            if payload.password is None:
                raise HTTPException(status.HTTP_409_CONFLICT, detail="password_required")
            if not verify_password(payload.password, user.hashed_password):
                raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="That password is not right")
            user.google_id = account.id
        try:
            db.commit()
        except IntegrityError as exc:  # the same person signed in twice at once
            db.rollback()
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Please try signing in again") from exc
        db.refresh(user)
    return TokenResponse(access_token=create_access_token(str(user.id)), user=UserRead.model_validate(user))


@router.post("/demo", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def demo(db: Annotated[Session, Depends(get_db)]) -> TokenResponse:
    """A private throwaway account with some travel history, deleted a day later."""
    yesterday = datetime.now(timezone.utc) - timedelta(days=1)
    db.execute(delete(User).where(User.email.like(f"%@{DEMO_DOMAIN}"), User.created_at < yesterday))
    catalog = get_catalog(settings.catalog_db_path)
    user = User(
        name="Demo Traveller",
        email=f"{secrets.token_hex(8)}@{DEMO_DOMAIN}",
        hashed_password=hash_password(secrets.token_urlsafe(32)),
    )
    db.add(user)
    db.flush()
    db.add(
        Preference(
            user_id=user.id, preferred_categories=["Relaxation", "Culture"], budget_min=0, budget_max=20000,
            preferred_locations=["South India"], extra_data={"home_city": catalog.match_city("Kochi").id},
        )
    )
    items = catalog.items.values()
    for city in DEMO_HISTORY:
        place = next(i for i in items if i.city.name == city and i.type == "poi")
        db.add(Interaction(user_id=user.id, interaction_type="liked_place", place_id=place.id))
    db.commit()
    db.refresh(user)
    return TokenResponse(access_token=create_access_token(str(user.id)), user=UserRead.model_validate(user))


@router.get("/me", response_model=UserRead)
def auth_me(current_user: Annotated[User, Depends(get_current_user)]) -> User:
    return current_user
