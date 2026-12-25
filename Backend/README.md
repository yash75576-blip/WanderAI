# WanderAI Backend

FastAPI backend for the WanderAI travel recommendation MVP. It stores users, preferences, interactions and saved places, and ranks real hotels, places and packages with the engine in `app/recommender/`.

## Prerequisites

- Python 3.12+
- PostgreSQL 14+
- A PostgreSQL database named `wanderai`

## Setup

```powershell
cd Backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Update `.env` with your PostgreSQL credentials and a real `JWT_SECRET_KEY`. Passwords are SHA-256 prehashed and then stored with bcrypt hashes; plain text passwords are never stored or returned.

## Environment

```env
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/wanderai
JWT_SECRET_KEY=replace-with-a-long-random-secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=1440
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
ML_SERVICE_URL=http://localhost:9000/recommendations
RECOMMENDATION_ENGINE=local
ML_TIMEOUT_SECONDS=8
```

`RECOMMENDATION_ENGINE` can be `local` (the built-in engine), `service` (send requests to `ML_SERVICE_URL`) or `mock` (two fixed samples).

## Database Migrations

```powershell
alembic upgrade head
```

To generate a future migration after model changes:

```powershell
alembic revision --autogenerate -m "describe change"
```

## Run

```powershell
uvicorn app.main:app --reload --host localhost --port 8000
```

API docs:

- `http://localhost:8000/docs`
- `http://localhost:8000/redoc`

## Tests

```powershell
pytest
```

Tests run against an in-memory database and the real travel dataset.

## API Summary

- `POST /api/auth/register`
- `POST /api/auth/login`
- `GET /api/auth/me`
- `GET /api/users/me`
- `PUT /api/users/me`
- `GET /api/preferences`
- `PUT /api/preferences`
- `POST /api/interactions`
- `POST /api/saved-places`
- `GET /api/saved-places`
- `DELETE /api/saved-places/{place_id}`
- `POST /api/recommendations`
- `GET /api/evaluation`

## Recommendation Engine

`data/APS-04.db` is an unmodified copy of the hackathon's synthetic dataset, and is opened read-only.

- `catalog.py` loads the dataset and scores keyword relevance (BM25).
- `query.py` reads city, budget, stars, duration, themes and negations from English, Hindi, Tamil or Malayalam text. It uses a word list, not a language model, so wording outside the list is only matched as keywords.
- `engine.py` combines the request with the user's preferences and history, and records the reason for each result.
- `evaluate.py` measures it and writes `data/evaluation.json`, which the app's evaluation page shows:

```powershell
python -m app.recommender.evaluate
```

Limits that come from the dataset: it has no hotel amenities, so a request for a pool or wifi can only match descriptions. It has no exchange rates, so rupee budgets are not applied to prices in other currencies. The relevance labels mostly reward the right city, so compare every score with the "City filter only" row.

## External ML Contract

With `RECOMMENDATION_ENGINE=service`, FastAPI sends user/application context to `ML_SERVICE_URL`:

```json
{
  "user_id": 1,
  "preferences": {
    "preferred_categories": ["Relaxation"],
    "budget_min": 5000,
    "budget_max": 25000,
    "preferred_locations": ["West India"]
  },
  "query": "quiet beach weekend",
  "filters": {},
  "context": {}
}
```

The ML service should return complete place data:

```json
{
  "recommendations": [
    {
      "id": "place-123",
      "name": "Solang Valley",
      "city": "Manali",
      "category": "Adventure",
      "rating": 4.7,
      "cost": 1500,
      "description": "...",
      "image": "...",
      "latitude": 32.3167,
      "longitude": 77.1567
    }
  ]
}
```
