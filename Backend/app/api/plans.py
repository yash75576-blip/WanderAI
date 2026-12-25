from datetime import date
from decimal import Decimal
from threading import Lock
from typing import Annotated, Any, Literal, get_args

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import AfterValidator, BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.recommendations import load_profile
from app.core.config import settings
from app.core.database import get_db
from app.models.user import User
from app.planner import MAX_DAYS, PlanError, make_plan
from app.recommender.catalog import get_catalog
from app.recommender.engine import Recommender, Scored, to_payload
from app.recommender.query import WORDS
from app.trip_text import read_trip

router = APIRouter()
planning = Lock()  # a plan briefly needs up to about 45 MB, so several at once could fill a small server


def known_theme(value: str) -> str:
    if value not in WORDS:
        raise ValueError("Unknown theme")
    return value


Interest = Literal[
    "adventure", "beach", "food", "heritage", "museum", "nature", "nightlife", "religious", "shopping", "viewpoint", "wellness", "wildlife"
]
INTERESTS = get_args(Interest)
Theme = Annotated[str, AfterValidator(known_theme)]


class Companion(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    interests: list[Interest] = Field(min_length=1, max_length=len(INTERESTS))


class PlanRequest(BaseModel):
    city_id: str
    start_date: date = Field(ge=date(2000, 1, 1), le=date(2100, 1, 1))
    days: int = Field(ge=1, le=MAX_DAYS)
    pace: Literal["relaxed", "balanced", "packed"] = "balanced"
    travellers: int = Field(default=1, ge=1, le=10)
    budget: Decimal | None = Field(default=None, gt=0, le=10**9)  # whole trip, in the city's currency
    exclude: list[str] = Field(default_factory=list, max_length=50)
    themes: list[Theme] = Field(default_factory=list, max_length=30)
    avoid: list[Theme] = Field(default_factory=list, max_length=30)
    companions: list[Companion] = Field(default_factory=list, max_length=5)

    @model_validator(mode="after")
    def everyone_travels(self) -> "PlanRequest":
        self.travellers = max(self.travellers, 1 + len(self.companions))
        return self


class Sentence(BaseModel):
    text: str = Field(min_length=1, max_length=300)
    today: date = Field(ge=date(2000, 1, 1), le=date(2100, 1, 1))  # the traveller's own date, for "tomorrow"


def at(place) -> list[float]:
    return [place.lat, place.lng]


def clock(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


@router.post("/read")
def read_sentence(payload: Sentence, current_user: Annotated[User, Depends(get_current_user)]) -> dict[str, Any]:
    trip = read_trip(get_catalog(settings.catalog_db_path), payload.text, payload.today)
    return {
        "city_id": trip.city.id if trip.city else None,
        "start_date": trip.start.isoformat() if trip.start else None,
        "days": trip.days,
        "pace": trip.pace,
        "travellers": trip.travellers,
        "budget": str(trip.budget) if trip.budget else None,
        "themes": trip.themes,
        "avoid": trip.avoid,
        "notes": trip.notes,
    }


@router.post("")
def plan_trip(
    payload: PlanRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    profile = load_profile(db, current_user)
    try:
        with planning:
            plan = make_plan(
                Recommender(get_catalog(settings.catalog_db_path)), profile, payload.city_id,
                payload.start_date, payload.days, payload.pace, payload.travellers, payload.budget, frozenset(payload.exclude),
                frozenset(payload.themes), frozenset(payload.avoid),
                [frozenset(c.interests) for c in payload.companions],
            )
    except PlanError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    hotel, reasons = plan["hotel"], plan["reasons"]
    group = [("You", profile.interests), *((c.name, set(c.interests)) for c in payload.companions)] if payload.companions else []
    stops = [s["item"] for day in plan["days"] for s in day["stops"]]
    return {
        "city": {"id": plan["city"].id, "name": plan["city"].name, "region": plan["city"].region, "at": at(plan["city"])},
        "currency": plan["currency"],
        "hotel": to_payload(hotel, 1) | {"at": at(hotel.item)} if hotel else None,
        "group": [
            {"name": name, "share": round(share, 3), "matches": sum(bool(i.kinds & interests) for i in stops)}
            for (name, interests), share in zip(group, plan["shares"])
        ],
        "nights": plan["nights"],
        "rooms": plan["rooms"],
        "costs": {"stay": str(plan["stay_cost"]), "activities": str(plan["activity_cost"]), "total": str(plan["total"])},
        "days": [
            {
                "date": day["date"].isoformat(),
                "back_by": clock(day["back"]) if day["stops"] else None,
                "stops": [
                    {
                        "start": clock(s["start"]),
                        "end": clock(s["end"]),
                        "travel_minutes": s["travel"],
                        "lunch_before": s["lunch_before"],
                        "suits": [name for name, interests in group if s["item"].kinds & interests],
                        "hours": f"{clock(s['item'].opens)}–{clock(s['item'].closes)}"
                        if s["item"].opens is not None and s["item"].closes is not None else None,
                        "at": at(s["item"]),
                        "place": to_payload(Scored(s["item"], 0, reasons[s["item"].id]), 1),
                    }
                    for s in day["stops"]
                ],
            }
            for day in plan["days"]
        ],
    }
