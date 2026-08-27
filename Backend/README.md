# WanderAI Backend

FastAPI backend for the WanderAI travel recommendation MVP. This service owns application data only: users, profiles/preferences, interactions, and saved places. Recommendation generation is intentionally delegated to the ML team's service through an isolated client in `app/services/ml_service.py`.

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
ML_MOCK_MODE=true
ML_TIMEOUT_SECONDS=8
```

Keep `ML_MOCK_MODE=true` until the ML service is ready.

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

Tests run against an in-memory database and mock ML mode.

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

## ML Contract

FastAPI sends user/application context to `ML_SERVICE_URL`:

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

The backend does not rank, embed, vector-search, train, or duplicate the ML team's travel dataset.
