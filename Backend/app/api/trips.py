import hmac
import secrets
from datetime import datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.plans import sign
from app.core.database import get_db
from app.models.trip import Trip
from app.models.user import User

router = APIRouter()
shared = APIRouter()

MAX_TRIPS = 50


class TripWrite(BaseModel):
    title: str | None = Field(default=None, max_length=120)
    plan: dict[str, Any] | None = None

    @field_validator("title")
    @classmethod
    def not_blank(cls, value: str | None) -> str | None:
        return value.strip() or None if value else None


class TripSummary(BaseModel):
    id: int
    title: str
    city: str
    start_date: str
    days: int
    total: str
    currency: str
    share_token: str | None
    updated_at: datetime


class TripRead(TripSummary):
    plan: dict[str, Any]


def summary(trip: Trip) -> dict[str, Any]:
    plan = trip.plan
    return {
        "id": trip.id, "title": trip.title, "city": plan["city"]["name"], "start_date": plan["days"][0]["date"],
        "days": len(plan["days"]), "total": plan["costs"]["total"], "currency": plan["currency"],
        "share_token": trip.share_token, "updated_at": trip.updated_at,
    }


def checked(user: User, plan: dict[str, Any]) -> dict[str, Any]:
    """The plan without its signature. Only plans this server made for this person are accepted."""
    shown = {k: v for k, v in plan.items() if k not in ("request", "signature", "notes")}
    try:
        genuine = hmac.compare_digest(sign(user, plan["request"], shown), plan["signature"])
    except (KeyError, TypeError):
        genuine = False
    if not genuine:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="This plan could not be checked. Plan the trip again, then save it.")
    return {**shown, "request": plan["request"], "signature": plan["signature"]}


def own_trip(trip_id: int, user: Annotated[User, Depends(get_current_user)], db: Annotated[Session, Depends(get_db)]) -> Trip:
    trip = db.scalar(select(Trip).where(Trip.id == trip_id, Trip.user_id == user.id))
    if trip is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return trip


OwnTrip = Annotated[Trip, Depends(own_trip)]


@router.post("", response_model=TripRead, status_code=status.HTTP_201_CREATED)
def save_trip(
    payload: TripWrite, user: Annotated[User, Depends(get_current_user)], db: Annotated[Session, Depends(get_db)]
) -> dict[str, Any]:
    plan = checked(user, payload.plan or {})
    if db.scalar(select(func.count()).select_from(Trip).where(Trip.user_id == user.id)) >= MAX_TRIPS:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=f"You can keep up to {MAX_TRIPS} trips. Delete one first.")
    days = len(plan["days"])
    title = payload.title or f"{days} {'day' if days == 1 else 'days'} in {plan['city']['name']}"
    trip = Trip(user_id=user.id, title=title, plan=plan)
    db.add(trip)
    db.commit()
    return {**summary(trip), "plan": trip.plan}


@router.get("", response_model=list[TripSummary])
def list_trips(user: Annotated[User, Depends(get_current_user)], db: Annotated[Session, Depends(get_db)]) -> list[dict[str, Any]]:
    trips = db.scalars(select(Trip).where(Trip.user_id == user.id).order_by(Trip.updated_at.desc(), Trip.id.desc()))
    return [summary(t) for t in trips]


@router.get("/{trip_id}", response_model=TripRead)
def read_trip(trip: OwnTrip) -> dict[str, Any]:
    return {**summary(trip), "plan": trip.plan}


@router.patch("/{trip_id}", response_model=TripRead)
def change_trip(
    payload: TripWrite, trip: OwnTrip, user: Annotated[User, Depends(get_current_user)], db: Annotated[Session, Depends(get_db)]
) -> dict[str, Any]:
    if payload.plan is not None:
        trip.plan = checked(user, payload.plan)
    if payload.title:
        trip.title = payload.title
    db.commit()
    return {**summary(trip), "plan": trip.plan}


@router.delete("/{trip_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_trip(trip: OwnTrip, db: Annotated[Session, Depends(get_db)]) -> None:
    db.delete(trip)
    db.commit()


@router.post("/{trip_id}/share", response_model=TripSummary)
def share_trip(trip: OwnTrip, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    """Turns the link on. Sharing again after stopping makes a new link, so the old one stays dead."""
    if trip.share_token is None:
        trip.share_token = secrets.token_urlsafe(16)
        db.commit()
    return summary(trip)


@router.delete("/{trip_id}/share", response_model=TripSummary)
def stop_sharing(trip: OwnTrip, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    trip.share_token = None
    db.commit()
    return summary(trip)


@shared.get("/{token}")
def read_shared_trip(token: str, response: Response, db: Annotated[Session, Depends(get_db)]) -> dict[str, Any]:
    """The trip for anyone with the link: the places and times, and nothing about who planned it or why these were picked."""
    trip = db.scalar(select(Trip).where(Trip.share_token == token))
    if trip is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="This trip is no longer shared.")
    response.headers["Cache-Control"] = "no-store"
    plain = lambda place: {**place, "matchReasons": []}
    plan = trip.plan
    return {
        "title": trip.title, "city": plan["city"], "currency": plan["currency"], "nights": plan["nights"], "rooms": plan["rooms"],
        "costs": plan["costs"], "group": [], "hotel": plain(plan["hotel"]) if plan["hotel"] else None,
        "days": [{**d, "stops": [{**s, "suits": [], "place": plain(s["place"])} for s in d["stops"]]} for d in plan["days"]],
    }
