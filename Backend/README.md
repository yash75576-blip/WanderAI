# WanderAI backend

FastAPI service for accounts, preferences, interactions, saved places and recommendations. See the [main README](../README.md) for setup and results.

## Settings

Copy `.env.example` to `.env`. Every setting is optional in development. In any other `APP_ENV`, `JWT_SECRET_KEY` is required.

## Recommender (`app/recommender/`)

| File | What it does |
|---|---|
| `catalog.py` | Loads `data/APS-04.db`, an unmodified copy of the dataset opened read-only, and scores keywords (BM25) |
| `query.py` | Reads city, budget, stars, duration, themes and negations from the request |
| `semantic.py` | Runs the language model. Run it as a module to download the model and rebuild `data/embeddings.npz` |
| `model.py` | Our suggestion model. Run it as a module to retrain and rebuild `data/suggestions.npz` |
| `engine.py` | Combines everything into a ranking with reasons |
| `evaluate.py` | Measures it and writes `data/evaluation.json`, which the website shows |

`app/planner.py` builds the day-by-day trips. Its module notes explain the algorithm.

If the dataset changes, run `semantic`, `model` and `evaluate` again, in that order.

## Tests

```bash
pytest
```

They use an in-memory database and the real dataset. API documentation is at `/docs` while the server runs.
