import json

import numpy as np

from app.recommender.catalog import get_catalog
from app.recommender.reviews import LABELS, PATH, fit, hotel_insights, load_reviews, sentences


def test_every_review_sentence_is_scored():
    known = json.loads(PATH.read_text(encoding="utf-8"))["sentences"]
    assert {s for r in load_reviews(get_catalog()) for s in sentences(r["body"])} == set(known)


def test_complaints_score_below_praise_in_every_language():
    known = json.loads(PATH.read_text(encoding="utf-8"))["sentences"]
    for group in json.loads(LABELS.read_text(encoding="utf-8")).values():
        scores = {o: [known[s]["score"] for s, v in group.items() if v["opinion"] == o] for o in ("praise", "complaint")}
        assert max(scores["complaint"]) < min(scores["praise"])


def test_fit_recovers_sentence_scores_from_whole_review_ratings():
    rng = np.random.default_rng(0)
    vectors, effect = np.eye(6), np.array([3, 1, 0, 0, -1, -3.0])
    rows = [list(rng.choice(6, 2, replace=False)) for _ in range(500)]
    ratings = np.array([effect[r].mean() for r in rows])
    weights = fit(vectors, rows, ratings, np.ones(6) / 6**0.5)
    assert np.allclose(vectors @ weights - (vectors @ weights).mean(), effect, atol=0.05)


def test_insights_quote_real_reviews_of_that_hotel():
    catalog = get_catalog()
    hotel = next(i.id for i in catalog.items.values() if i.type == "hotel")
    bodies = " ".join(r["body"] for r in load_reviews(catalog) if r["hotel_id"] == hotel)
    insights = hotel_insights(catalog, hotel)
    assert insights["reviews"] == 25 and insights["pros"] and insights["cons"]
    for topic in insights["pros"] + insights["cons"]:
        assert 1 <= topic["reviews"] <= 25 and all(q["text"] in bodies for q in topic["quotes"])


def test_review_api(client, auth_headers):
    hotel = next(i.id for i in get_catalog().items.values() if i.type == "hotel")
    assert client.get(f"/api/hotels/{hotel}/reviews", headers=auth_headers).json()["reviews"] == 25
    assert client.get("/api/hotels/unknown/reviews", headers=auth_headers).status_code == 404
    assert client.get(f"/api/hotels/{hotel}/reviews").status_code == 401
