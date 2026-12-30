import hashlib
import hmac
import json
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
from app.planner import MAX_DAYS, Changes, PlanError, make_plan
from app.recommender.catalog import get_catalog
from app.recommender.engine import Profile, Recommender, Scored, to_payload
from app.recommender.query import WORDS
from app.trip_edit import State, describe, read_edit, replace_one, split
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
    # Days, counted from 0, with their own first and last minute after midnight.
    hours: dict[int, tuple[int, int]] = Field(default_factory=dict, max_length=MAX_DAYS)

    @model_validator(mode="after")
    def everyone_travels(self) -> "PlanRequest":
        self.travellers = max(self.travellers, 1 + len(self.companions))
        if any(not 0 <= day < MAX_DAYS or not 0 <= start < end <= 24 * 60 for day, (start, end) in self.hours.items()):
            raise ValueError("Those hours are not possible")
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


class EditRequest(BaseModel):
    """A typed change, or the one stop to replace, for the plan on screen."""

    request: PlanRequest
    days: list[list[str]] = Field(min_length=1, max_length=MAX_DAYS)  # the activity ids of each day
    hotel_id: str | None = None
    text: str = Field(default="", max_length=300)
    replace: str | None = None
    today: date = Field(ge=date(2000, 1, 1), le=date(2100, 1, 1))


def make(payload: PlanRequest, profile: Profile, changes: Changes | None = None) -> dict[str, Any]:
    with planning:
        return make_plan(
            Recommender(get_catalog(settings.catalog_db_path)), profile, payload.city_id,
            payload.start_date, payload.days, payload.pace, payload.travellers, payload.budget, frozenset(payload.exclude),
            frozenset(payload.themes), frozenset(payload.avoid),
            [frozenset(c.interests) for c in payload.companions], hours=payload.hours, changes=changes,
        )


def sign(user: User, request: dict[str, Any], plan: dict[str, Any]) -> str:
    """Proves later that this server made this plan for this person, so a saved or shared trip cannot be made up."""

    def plain(value):  # a browser sends 26.0 back as 26
        if isinstance(value, dict):
            return {k: plain(v) for k, v in value.items()}
        if isinstance(value, (list, tuple)):
            return [plain(v) for v in value]
        return int(value) if isinstance(value, float) and value.is_integer() else value

    text = json.dumps(["plan", user.id, plain(request), plain(plan)], sort_keys=True)
    return hmac.new(settings.jwt_secret_key.encode(), text.encode(), hashlib.sha256).hexdigest()


def answer(user: User, payload: PlanRequest, plan: dict[str, Any]) -> dict[str, Any]:
    request, shown = payload.model_dump(mode="json"), present(payload, plan)
    return {**shown, "request": request, "signature": sign(user, request, shown)}


def refuse(exc: PlanError) -> HTTPException:
    return HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc))


@router.post("")
def plan_trip(
    payload: PlanRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    try:
        plan = make(payload, load_profile(db, current_user))
    except PlanError as exc:
        raise refuse(exc) from exc
    return answer(current_user, payload, plan)


@router.post("/edit")
def edit_trip(
    payload: EditRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    """Changes part of a plan and leaves the rest as it is where possible. Returns the plan with `notes` on what changed."""
    catalog, profile = get_catalog(settings.catalog_db_path), load_profile(db, current_user)
    ids = [i for day in payload.days for i in day]
    known = all(i in catalog.items and catalog.items[i].type == "poi" and catalog.items[i].city.id == payload.request.city_id for i in ids)
    hotel = catalog.items.get(payload.hotel_id) if payload.hotel_id else None
    if not known or len(set(ids)) != len(ids) or len(payload.days) != payload.request.days or (hotel is None) != (payload.request.days == 1):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="That plan does not match its details. Plan the trip again.")

    request = payload.request
    first = state = State(request.model_dump(), [[catalog.items[i] for i in day] for day in payload.days], hotel)
    parts = [""] if payload.replace else split(payload.text)[:3]
    if not parts:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Type what you would like to change.")
    notes, plan = [], None
    try:
        for part in parts:
            attempts = replace_one(catalog, payload.replace, state, payload.today) if payload.replace else read_edit(catalog, part, state, payload.today)
            for n, attempt in enumerate(attempts):
                request = PlanRequest.model_validate(attempt.trip)
                try:
                    plan = make(request, profile, attempt.changes)
                except PlanError:
                    if n == len(attempts) - 1:
                        raise
                    continue
                notes += [attempt.note] if attempt.note else []
                break
            stops = [[s["item"] for s in day["stops"]] for day in plan["days"]]
            state = State(request.model_dump(), stops, plan["hotel"].item if plan["hotel"] else None)
    except PlanError as exc:
        raise refuse(exc) from exc
    money = lambda amount: f"{'₹' if plan['currency'] == 'INR' else plan['currency'] + ' '}{amount:,.0f}"
    changed = describe(first, state, money)
    if not changed and first.trip == state.trip and first.hotel is state.hotel:
        changed = ["Nothing needed to change."]
    if state.trip["budget"] and state.trip["budget"] != first.trip["budget"]:
        changed.insert(0, f"The budget is now {money(state.trip['budget'])} and the plan costs {money(plan['total'])}.")
    return {**answer(current_user, request, plan), "notes": [*changed, *notes]}


def present(payload: PlanRequest, plan: dict[str, Any]) -> dict[str, Any]:
    hotel, reasons = plan["hotel"], plan["reasons"]
    group = [("You", plan["own_interests"]), *((c.name, set(c.interests)) for c in payload.companions)] if payload.companions else []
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
