from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, evaluation, interactions, preferences, recommendations, saved_places, users
from app.core.config import settings


app = FastAPI(
    title="WanderAI Backend",
    description="Application backend for auth, preferences, interactions, saved places, and ML-backed travel recommendations.",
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
app.include_router(evaluation.router, prefix="/api/evaluation", tags=["evaluation"])


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}
