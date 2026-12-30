# WanderAI backend

FastAPI service for accounts, preferences, interactions, saved places, saved trips and recommendations. See the [main README](../README.md) for setup and results.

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
| `reviews.py` | Trains the review model and finds each hotel's pros and cons. Run it as a module to rebuild `data/reviews.json`. It uses the hand-written `data/review_labels.json` |
| `review_training.py` | Teaches the review model good from bad on real guest reviews. Run it as a module to download them (137 MB, kept out of git) and rebuild `data/opinion.npz` |
| `learning.py` | Retrains the suggestion model on visitors' choices after every 50 or more, and keeps it only if it proves better. Run it as a module to repeat the test on simulated visitors |
| `evaluate.py` | Measures it and writes `data/evaluation.json`, which the website shows |

`app/planner.py` builds the day-by-day trips. Its module notes explain the algorithm.
`app/trip_text.py` reads a trip from one sentence. `data/trip_sentences.json` holds its test sentences.
`app/trip_edit.py` changes a plan from a typed request. `data/plan_edits.json` holds its test requests.

If the dataset changes, run `semantic`, `model`, `review_training`, `reviews`, `learning` and `evaluate` again, in that order.

## Tests

```bash
python -m pytest
```

They use an in-memory database and the real dataset. API documentation is at `/docs` while the server runs.
