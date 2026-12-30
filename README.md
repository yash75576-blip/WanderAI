# WanderAI

A travel recommender that ranks 1,260 hotels, activities and tour packages, understands requests in English, Hindi, Tamil and Malayalam, says why it suggested each one, plans the trip day by day, and changes the plan when you ask. Trips can be saved, shared by link and downloaded as a PDF. All of its models run inside the app, with no calls to outside AI services.

**[Try it live](https://wanderai-qpa5.onrender.com)** with no sign-up. The free server sleeps when unused, so the first visit can take a minute or more.

![Suggestions with a reason for each place](docs/suggestions.jpg)

A three-day plan, fitted around opening hours, closed days, travel, lunch and the budget:

![Day-by-day trip plan for Jaipur](docs/trip-plan.jpg)

A Tamil search for "I want to see elephants and tigers". None of these words are in the app's word list, so the language model finds the match (taken before the city photos were added):

![Tamil search returning elephant camps](docs/tamil-search.jpg)

Each day's route on a map the app draws itself:

![Trip map for three days in Jaipur](docs/trip-map.jpg)

What guests like and complain about at each hotel, with their own words, in up to seven languages:

![Review pros and cons for a hotel in Kochi](docs/hotel-reviews.jpg)

The app's "How it works" page lets visitors question the trained model directly:

![Live predictions for a traveller from Kochi](docs/how-it-works.jpg)

## How it works

```mermaid
flowchart LR
    U[React website] -->|search, like, save, skip| A[FastAPI]
    A <--> D[(Accounts and history)]
    A --> Q[Query reader<br/>city, budget, stars, themes]
    A --> S[Language model<br/>multilingual-e5-small]
    A --> M[Our suggestion model<br/>two-tower network]
    C[(APS-04 travel dataset)] --> Q & S & M
    C --> V[Our review model] -->|pros and cons| U
    Q & S & M --> R[Ranker with reasons] --> U
    R --> P[Trip planner] --> U
```

- **Suggestion model:** a two-tower network written and trained from scratch in NumPy on 12,339 traveller interactions. It learns which places suit a traveller from their home city and where they have been. The gradients are checked against finite differences in the tests.
- **Language model:** the pretrained `multilingual-e5-small`, run on the CPU through ONNX. It matches requests to places by meaning.
- **Review model:** first learns good from bad on 24,000 sentences from real Booking.com reviews, where guests wrote what they liked and disliked in separate boxes (logistic regression on the language model's vectors). Then it learns from the ratings of this dataset's 3,587 English reviews. A review has one rating but several sentences, so its rating is modelled as the average score of its sentences (ridge regression). The same weights then score sentences in Hindi, Tamil, Malayalam, Bengali, Marathi and Telugu.
- **Query reader:** picks out the city, price, star rating, duration and negations ("not crowded").
- **Ranker:** combines these signals with keyword search. A search follows the request first, then personal taste. Likes, saves and skips change the next suggestions straight away.
- **Trip sentence reader:** turns "3 days in Jaipur under ₹15,000 with kids", in English, Hindi or Hindi in Latin letters, into a city, dates, days, people, budget, pace and interests. It uses written rules, says what it assumed, and leaves every detail open to change.
- **Changing a plan:** "make day 2 cheaper" or "swap the museum for something outdoors" becomes rules about what each day must hold, and the planner finds the best plan that obeys them. Days that were not mentioned stay as they are when that is possible. It uses written rules and says what it changed.
- **Learning from visitors:** likes and saves are paired with places the same person skipped, and the suggestion model is tuned to put the liked one first. Three people in ten are never trained on. A new model replaces the current one only if it orders their choices better, by a margin that holds in 99% of resamples of those people, and still remembers the dataset. Otherwise nothing changes.
- **Shared trips:** a link nobody can guess shows the places and times, and nothing about who planned them. It can be switched off at any time.
- **Group trips:** each person gets a name and interests. The planner knows every set of activities the days can hold, so it finds the plan in which the least satisfied person gets the largest share of their own ideal trip.
- **Trip map:** drawn by the app from the dataset's coordinates, without a map service.
- **Trip planner:** dynamic programming over every group of a city's activities. For each day it finds the groups that can be finished in time, then joins the days without repeats and keeps the best total within the budget. The tests compare it with trying every order and every split on smaller cases.

## Measured results

Run `python -m app.recommender.evaluate` in `Backend/` to reproduce these.

**Personalisation.** Each of 600 travellers' latest new place was hidden from training, then predicted. The figure is how often its city was in the top 5 of 60.

| Method | Right city in the top 5 |
|---|---|
| Most popular places overall (all a new traveller could get otherwise) | 7.8% |
| The traveller's own most visited cities | 28.7% |
| **Our model, history only** | **36.0%** |
| **Our model, home city only (a new traveller)** | **38.3%** |
| Our model, both | 38.0% |
| Simple rule: home city, then home region | 38.8% |
| Estimated limit for this dataset | about 40% |

The app asks new travellers for their home city because of this result.

**Trip planning.** One three-day trip to each of the 60 cities, with the same hours, travel times and lunch breaks for every method.

| Method | Activities per trip | Travel per activity |
|---|---|---|
| **Our planner** | **11.5** | 24 min |
| Nearest activity first | 9.2 | 20 min |
| Best match first | 8.4 | 34 min |

**Group trips.** 180 made-up groups of four, each person with two random interests, on two-day trips. A share of 100% is the best trip possible if it were planned only for that person.

| Plan | Least satisfied person's share | Average share |
|---|---|---|
| **Our fair plan** | **94%** | 96% |
| Best for the average | 93% | 97% |
| Best for one person | 85% | 93% |

**Reading a trip sentence.** All 36 test sentences (20 English, 12 Hindi, 4 Hindi in Latin letters) were read correctly on the first scored run. They were written before the reader, but by the same author, so real requests will fail more often. Later fixes came from other, messier sentences.

**Search.** The first column is ranking quality (NDCG) on the dataset's 120 labelled queries. The second is the share of the top 10 in the right category, for 24 everyday requests in four languages.

| Method | 120 labelled queries | Everyday wording |
|---|---|---|
| Keyword search | 0.51 | not measured |
| City filter only | 0.66 | not measured |
| Hybrid without the language model | 0.68 | 18% |
| **Hybrid** | **0.66** | **84%** |

**Changing a plan by typing.** 21 of 24 new requests worked on their first run. The other three were then fixed, and all of them are now tests. The author of the reader also wrote the requests, so real ones will fail more often.

**Learning from visitors.** No real visitor has trained the live model yet, so this tests the procedure on simulated ones, 40 rounds each. "Right" is how often the liked place scores above the skipped one, for people the model never trained on.

| Simulated visitors | Right before | Right after | New model accepted |
|---|---|---|---|
| 40 who share a clear taste | 52% | 57% | 7 of 40 |
| 100 who share a clear taste | 49% | 58% | 24 of 40 |
| 200 who share a clear taste | 50% | 60% | 37 of 40 |
| 40 who click at random | 49% | 50% | 2 of 40 |
| 100 who click at random | 50% | 51% | 1 of 40 |
| 200 who click at random | 50% | 50% | 2 of 40 |

The check is not perfect: 5 of 120 models trained on random clicks got through. Those were no better and no worse than the model they replaced.

**Real hotel reviews.** Telling praise from complaint in 4,000 sentences from 2,177 hotels that were not in training, half of each kind.

| Method | Right |
|---|---|
| **Our review model** | **90.2%** |
| Language model alone, untrained | 86.3% |

**This dataset's reviews.** How often a praising sentence scores above a complaining one. 50% is a coin toss. "Untrained" is the language model's own sense of good and bad, without learning from any rating.

| Sentences | Our review model | Untrained |
|---|---|---|
| English remarks seen in training | 100% | 64% |
| 28 hand-labelled sentences in six other languages | 100% | 96% |
| Kinds of English remark it never met | 83% | 68% |

It also names the right topic for 89% of the 28 sentences. Before it learned from real reviews, it scored 54% on the last row.

What these numbers do not show:

- The 120 queries' labels mostly reward being in the right city, so a plain city filter does as well as the full engine.
- The 24 everyday requests were written for this project and also used to check ranking changes. Treat that column as a sanity check, not a benchmark.
- If the home city is known, a simple rule does as well as the trained model. Within a home region the dataset spreads visits evenly between cities, so there is little left to learn. The limit above assumes exactly that spread.
- Two further ideas did not help and were left out: training on shortened histories, and learning the search ranking from the labelled queries. On queries it had not seen, the learned ranking scored 0.65 against 0.66 for the current one.
- The 7,500 reviews are built from only 82 different sentences, so a random split would test on sentences already seen. The review results are small checks for that reason, and the 28 sentences were also looked at while choosing settings. On the kinds of remark it never met, the real reviews alone scored 88% and adding this dataset's ratings brought that to 83%, a gap too small to read much into with so few sentences.
- The simulated visitors share a taste by design. Real visitors may not, and then the check should refuse the new model.
- The group shares measure how well a plan fits the interests people pick. Nobody has rated a real group trip.
- The planner is optimal for its own rules. Its travel times are estimates from straight-line distance.
- The dataset is synthetic. It has no photos, hotel amenities or exchange rates, so the app shows labelled photos of the real city instead of the made-up place, cannot filter by amenity, and applies rupee budgets only to rupee prices.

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

### Google sign-in (optional)

Create a web client ID in the [Google Cloud console](https://console.cloud.google.com/auth/clients). Under **Authorized JavaScript origins** add `http://localhost`, `http://localhost:5173`, `http://localhost:8000` and the address of your live site. Then set `GOOGLE_CLIENT_ID` in `Backend/.env`, or in the host's environment settings. No client secret is needed, and without an ID the button stays hidden.

The server checks Google's signature on every sign-in and stores the Google account's number, name and email address. If the email already has a password account, its password is asked for once before the two are connected.

## Put it online

`render.yaml` sets the app up on [Render](https://render.com) as one free service: choose **New > Blueprint**, connect this repository, and paste a PostgreSQL address when asked for `DATABASE_URL`. In testing, memory peaked at 383 MB, under the free limit of 512 MB. The free service sleeps after 15 minutes without visitors and takes a minute or more to wake.

Anywhere else, the `Dockerfile` builds one container that serves the website and the API on `PORT` (7860 by default). Set `JWT_SECRET_KEY` to a private random value, or it refuses to start. Set `DATABASE_URL` to a PostgreSQL database to keep accounts between restarts.

## Credits

Dataset: Kognivera Hackathon 2026, problem APS-04 (synthetic). Language model: [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small), MIT licence. Review training: [Booking.com accommodation reviews](https://huggingface.co/datasets/Booking-com/accommodation-reviews), used here for a non-commercial project. Its page asks for non-commercial use and links to CC BY-SA 4.0. This repository holds only the 385 learned weights, not the reviews. City photos: Wikimedia Commons, resized, each with its author and licence in [`cityPhotos.json`](Frontend/src/data/cityPhotos.json) and on the "How it works" page.
