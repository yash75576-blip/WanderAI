# WanderAI

A travel recommender that ranks 1,260 hotels, activities and tour packages, understands requests in English, Hindi, Tamil and Malayalam, and says why it suggested each one. Both of its models run inside the app, with no calls to outside AI services.

![Suggestions with a reason for each place](docs/suggestions.jpg)

A Tamil search for "I want to see elephants and tigers". None of these words are in the app's word list, so the language model finds the match:

![Tamil search returning elephant camps](docs/tamil-search.jpg)

## How it works

```mermaid
flowchart LR
    U[React website] -->|search, like, save, skip| A[FastAPI]
    A <--> D[(Accounts and history)]
    A --> Q[Query reader<br/>city, budget, stars, themes]
    A --> S[Language model<br/>multilingual-e5-small]
    A --> M[Our suggestion model<br/>two-tower network]
    C[(APS-04 travel dataset)] --> Q & S & M
    Q & S & M --> R[Ranker with reasons] --> U
```

- **Suggestion model:** a two-tower network written and trained from scratch in NumPy on 12,339 traveller interactions. It learns which places suit a traveller from where they have been. The gradients are checked against finite differences in the tests.
- **Language model:** the pretrained `multilingual-e5-small`, run on the CPU through ONNX. It matches requests to places by meaning.
- **Query reader:** picks out the city, price, star rating, duration and negations ("not crowded").
- **Ranker:** combines these signals with keyword search. A search follows the request first, then personal taste. Likes, saves and skips change the next suggestions straight away.

## Measured results

Run `python -m app.recommender.evaluate` in `Backend/` to reproduce these.

**Personalisation.** Each of 600 travellers' latest new place was hidden from training, then predicted. The figure is how often its city was in the top 5 of 60.

| Method | Right city in the top 5 |
|---|---|
| Popularity | 7.8% |
| Most visited cities | 28.7% |
| **Our model, history only (as in the app)** | **36.0%** |
| Our model, home city also known | 38.0% |
| Simple rule: home city, then home region | 38.8% |

**Search.** The first column is ranking quality (NDCG) on the dataset's 120 labelled queries. The second is the share of the top 10 in the right category, for 24 everyday requests in four languages.

| Method | 120 labelled queries | Everyday wording |
|---|---|---|
| Keyword search | 0.51 | not measured |
| City filter only | 0.66 | not measured |
| Hybrid without the language model | 0.68 | 18% |
| **Hybrid** | **0.66** | **84%** |

What these numbers do not show:

- The 120 queries' labels mostly reward being in the right city, so a plain city filter does as well as the full engine.
- The 24 everyday requests were written for this project and also used to check ranking changes. Treat that column as a sanity check, not a benchmark.
- If the traveller's home city is known, a simple rule matches the trained model. The model's advantage is when only their history is known.
- The dataset is synthetic. It has no photos, hotel amenities or exchange rates, so the app shows category artwork, cannot filter by amenity, and applies rupee budgets only to rupee prices.

## Run it

You need Python 3.12 and Node 22. In one terminal:

```bash
cd Backend
python -m venv .venv
.venv/Scripts/activate            # macOS and Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m app.recommender.semantic   # downloads the language model once, 125 MB
alembic upgrade head
uvicorn app.main:app --reload
```

In another:

```bash
cd Frontend
npm ci
npm run dev
```

Open http://localhost:5173 and choose **Try the demo, no sign-up**. Without the language model the app still works, using keywords and its word list.

## Put it online

The `Dockerfile` builds one container that serves the website and the API on `PORT` (7860 by default). Set `JWT_SECRET_KEY` to a private random value, or it refuses to start. Set `DATABASE_URL` to a PostgreSQL database to keep accounts between restarts.

## Credits

Dataset: Kognivera Hackathon 2026, problem APS-04 (synthetic). Language model: [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small), MIT licence.
