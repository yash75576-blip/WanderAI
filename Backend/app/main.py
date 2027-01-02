from contextlib import asynccontextmanager
from pathlib import Path
from threading import Thread

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import auth, evaluation, hotels, interactions, places, plans, preferences, recommendations, saved_places, trips, users
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.migrations import upgrade_if_needed
from app.recommender.catalog import get_catalog
from app.recommender.engine import Recommender
from app.recommender.learning import load_learned


@asynccontextmanager
async def load_models(_app: FastAPI):
    """Online, show pages as soon as possible and load the language model meanwhile. A search waits until it is ready."""
    if settings.app_env != "development":
        upgrade_if_needed()
        catalog = get_catalog(settings.catalog_db_path)
        load_learned(SessionLocal, catalog)
        Thread(target=lambda: Recommender(catalog).recommend("warm up"), daemon=True).start()
    yield


app = FastAPI(
    lifespan=load_models,
    title="WanderAI Backend",
    description="Application backend for auth, preferences, interactions, saved places, and travel recommendations.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(users.router, prefix="/api/users", tags=["users"])
app.include_router(preferences.router, prefix="/api/preferences", tags=["preferences"])
app.include_router(interactions.router, prefix="/api/interactions", tags=["interactions"])
app.include_router(saved_places.router, prefix="/api/saved-places", tags=["saved places"])
app.include_router(recommendations.router, prefix="/api/recommendations", tags=["recommendations"])
app.include_router(places.router, prefix="/api/cities", tags=["cities"])
app.include_router(hotels.router, prefix="/api/hotels", tags=["hotels"])
app.include_router(plans.router, prefix="/api/plans", tags=["trip plans"])
app.include_router(trips.router, prefix="/api/trips", tags=["trips"])
app.include_router(trips.shared, prefix="/api/shared", tags=["trips"])
app.include_router(evaluation.router, prefix="/api/evaluation", tags=["evaluation"])


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


website = Path(settings.frontend_dir).resolve()
if (website / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=website / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def serve_website(path: str) -> FileResponse:
        if path.startswith("api/"):
            raise HTTPException(status_code=404)
        file = (website / path).resolve()
        # Unknown paths are pages of the single-page app. Never leave the website folder.
        inside = file.is_relative_to(website) and file.is_file()
        # Google's sign-in button needs the page address when testing over plain http.
        headers = {"Referrer-Policy": "no-referrer-when-downgrade"} if settings.app_env == "development" else None
        if path.startswith("trip/"):  # shared trips stay out of search engines, and links on them do not reveal the address
            headers = {"Referrer-Policy": "no-referrer", "X-Robots-Tag": "noindex, nofollow"}
        return FileResponse(file if inside else website / "index.html", headers=headers)
