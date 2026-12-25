from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_current_user
from app.core.config import settings
from app.models.user import User
from app.recommender.catalog import get_catalog
from app.recommender.model import Traveller, get_model

router = APIRouter()


@router.get("")
def list_cities(current_user: Annotated[User, Depends(get_current_user)]) -> list[dict[str, str]]:
    catalog = get_catalog(settings.catalog_db_path)
    return [
        {"id": c.id, "name": c.name, "region": c.region, "currency": catalog.currencies[c.id]}
        for c in sorted(catalog.cities.values(), key=lambda c: c.name)
    ]


@router.get("/likely")
def likely_cities(
    current_user: Annotated[User, Depends(get_current_user)],
    home: str | None = None,
    visited: Annotated[list[str], Query(max_length=10)] = [],
) -> list[dict[str, Any]]:
    """What the trained model expects for a traveller described only by cities. Used by the "How it works" page."""
    catalog = get_catalog(settings.catalog_db_path)
    model = get_model(catalog)
    if model is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="The suggestion model is not trained yet")
    # A visited city counts as one visit to each of its places, so no single place skews the answer.
    history = [("like", i.id) for city in visited for i in catalog.items.values() if i.city.id == city]
    traveller: Traveller = model.space.traveller(history, home)
    return [
        {"id": city, "name": catalog.cities[city].name, "region": catalog.cities[city].region, "chance": round(p, 4)}
        for city, p in model.likely_cities(traveller)[:8]
    ]
