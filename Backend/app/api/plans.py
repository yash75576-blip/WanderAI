from datetime import date
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.recommendations import load_profile
from app.core.config import settings
from app.core.database import get_db
from app.models.user import User
from app.planner import MAX_DAYS, PlanError, make_plan
from app.recommender.catalog import get_catalog
from app.recommender.engine import Recommender, Scored, to_payload

router = APIRouter()


class PlanRequest(BaseModel):
    city_id: str
    start_date: date = Field(ge=date(2000, 1, 1), le=date(2100, 1, 1))
    days: int = Field(ge=1, le=MAX_DAYS)
    pace: Literal["relaxed", "balanced", "packed"] = "balanced"
    travellers: int = Field(default=1, ge=1, le=10)
    budget: Decimal | None = Field(default=None, gt=0, le=10**9)  # whole trip, in the city's currency
    exclude: list[str] = Field(default_factory=list, max_length=50)


def clock(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


@router.post("")
def plan_trip(
    payload: PlanRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> dict[str, Any]:
    try:
        plan = make_plan(
            Recommender(get_catalog(settings.catalog_db_path)), load_profile(db, current_user), payload.city_id,
            payload.start_date, payload.days, payload.pace, payload.travellers, payload.budget, frozenset(payload.exclude),
        )
    except PlanError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    hotel, reasons = plan["hotel"], plan["reasons"]
    return {
        "city": {"id": plan["city"].id, "name": plan["city"].name, "region": plan["city"].region},
        "currency": plan["currency"],
        "hotel": to_payload(hotel, 1) if hotel else None,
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
                        "hours": f"{clock(s['item'].opens)}–{clock(s['item'].closes)}"
                        if s["item"].opens is not None and s["item"].closes is not None else None,
                        "place": to_payload(Scored(s["item"], 0, reasons[s["item"].id]), 1),
                    }
                    for s in day["stops"]
                ],
            }
            for day in plan["days"]
        ],
    }
