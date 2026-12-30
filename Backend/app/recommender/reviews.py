"""What guests praise and complain about, learned from the dataset's hotel reviews.

    python -m app.recommender.reviews    # trains, measures, and saves data/reviews.json

Everything is learned from the English reviews and then applied to all languages, because the local
language model gives sentences with the same meaning similar vectors in any language.

- Opinion: a review has one rating but several sentences. Its rating is modelled as the average score of
  its sentences (ridge regression on their vectors), which gives every single sentence a score.
- Topic: a sentence gets the topic of the most similar labelled English sentence or topic phrase.

The dataset repeats a small set of sentences, so each is scored once here and only looked up by the app.
"""
import json
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np

from app.recommender.catalog import Catalog, get_catalog
from app.recommender.semantic import Encoder

DATA = Path(__file__).resolve().parents[2] / "data"
PATH = DATA / "reviews.json"
OPINION = DATA / "opinion.npz"  # what real guest reviews teach about good and bad: see review_training.py
LABELS = DATA / "review_labels.json"  # written by hand; the other languages are used only for testing
RIDGE = 1e-4
# Compared with the average rating. In between, a sentence is neither praise nor a complaint.
# Set by looking at the labelled sentences, so how well these cut-offs work is not reported as a result.
PRAISE, COMPLAINT = 0.3, -0.2

TOPICS = {
    "Food": ["breakfast and food"],
    "Wi-Fi": ["wi-fi and internet"],
    "Staff": ["helpful staff", "early check-in at reception"],
    "Cleanliness": ["a spotless clean room", "housekeeping"],
    "Noise": ["street noise", "hearing the neighbours through thin walls"],
    "Hot water": ["hot water in the shower"],
    "Location": ["good location, walking distance to sights", "getting a taxi"],
    "Value": ["good value for the price", "cheaper than other hotels"],
    "Facilities": ["a lovely garden, courtyard or terrace", "the lift was not working"],
    "Room size": ["a small room, not as large as in the pictures"],
}
# "Good" against "bad" with no training at all, kept as the comparison.
OPPOSITES = [
    ("The food was delicious.", "The food was bad."), ("The room was very clean.", "The room was dirty."),
    ("The staff were kind and helpful.", "The staff were rude."), ("Great location.", "Terrible location."),
    ("Everything worked perfectly.", "Nothing worked, it was broken."), ("Fast internet.", "Slow internet."),
    ("Quiet and peaceful.", "Noisy and disturbing."),
]


def sentences(body: str) -> list[str]:
    return [s for s in re.split(r"(?<=[.!?।])\s+", body.strip()) if s]


def is_fragment(sentence: str, language: str) -> bool:
    """English fragments such as "Thin walls." only echo the sentence next to them, so they are not quoted."""
    return language.startswith("en") and len(sentence.split()) <= 5


def load_reviews(catalog: Catalog) -> list[dict]:
    db = catalog.connect()
    try:
        return [dict(r) for r in db.execute("SELECT * FROM hotel_reviews ORDER BY stay_date DESC, review_id")]
    finally:
        db.close()


def fit(vectors: np.ndarray, rows: list[list[int]], ratings: np.ndarray, direction: np.ndarray) -> np.ndarray:
    """One weight per vector dimension. The good-bad direction is fitted first, then ridge on what is left."""
    x = np.stack([vectors[r].mean(0) for r in rows])
    x, y = x - x.mean(0), ratings - ratings.mean()
    along = x @ direction
    slope = (along @ y) / (along @ along + 1e-9)
    rest = np.linalg.solve(x.T @ x + RIDGE * len(x) * np.eye(x.shape[1]), x.T @ (y - slope * along))
    return rest + slope * direction


def ordered(praise: list[float], complaint: list[float]) -> float:
    """How often a praising sentence scores above a complaining one."""
    return float(np.mean([(p > c) + 0.5 * (p == c) for p in praise for c in complaint]))


def train(catalog: Catalog) -> dict:
    reviews = load_reviews(catalog)
    languages = {}
    for r in reviews:
        for s in sentences(r["body"]):
            languages[s] = "en" if r["language"].startswith("en") else r["language"]
    texts = sorted(languages)
    index = {s: n for n, s in enumerate(texts)}
    encoder = Encoder()
    # One at a time, because the quantised model's output shifts slightly with whatever shares the batch.
    embed = lambda group: np.vstack([encoder.encode([f"query: {text}"]) for text in group])
    raw = embed(texts)
    english = [n for n, s in enumerate(texts) if languages[s] == "en"]
    vectors = raw - raw[english].mean(0)
    good, bad = (embed([pair[side] for pair in OPPOSITES]) for side in (0, 1))
    plain = (good - bad).mean(0)
    with np.load(OPINION) as saved:
        public, opinion_measured = saved["weights"][:-1].astype(float), json.loads(str(saved["measured"]))
    # The starting point, which this dataset's ratings then correct.
    direction = public / np.linalg.norm(public)

    rows, ratings = [], []
    for r in reviews:
        if r["language"].startswith("en"):
            rows.append([index[s] for s in sentences(r["body"])])
            ratings.append(r["rating"])
    ratings = np.array(ratings, dtype=float)
    # Ratings cannot tell apart sentences that only ever appear together, so those share one vector.
    together = defaultdict(set)
    for n, row in enumerate(rows):
        for text in row:
            together[text].add(n)
    pairs = defaultdict(list)
    for text, where in together.items():
        pairs[frozenset(where)].append(text)
    for members in pairs.values():
        vectors[members] = vectors[members].mean(0)
    weights = fit(vectors, rows, ratings, direction)
    average = np.stack([vectors[r].mean(0) for r in rows]).mean(0)
    scores = (vectors - average) @ weights  # above or below the average rating

    labels = json.loads(LABELS.read_text(encoding="utf-8"))
    kinds = defaultdict(list)  # the same English sentence with other details filled in
    for text, v in labels["english"].items():
        kinds[v["kind"], v["opinion"], v["topics"][0] if v["topics"] else None].append(index[text])
    examples = [(topic, raw[members].mean(0)) for (_, _, topic), members in kinds.items()]
    phrases = [(topic, phrase) for topic, texts_ in TOPICS.items() for phrase in texts_]
    examples += zip([t for t, _ in phrases], embed([phrase for _, phrase in phrases]))
    known = np.stack([v / np.linalg.norm(v) for _, v in examples])
    topics = [examples[n][0] for n in (raw @ known.T).argmax(1)]

    other = labels["other_languages"]
    pick = lambda wanted, by, group=other: [by[index[s]] for s, v in group.items() if v["opinion"] == wanted]
    untrained, public_only = vectors @ plain, raw @ public  # the comparison: good against bad, without learning from any rating
    on_topic = [topics[index[s]] in (v["topics"] or [None]) for s, v in other.items()]

    # The harder question: a kind of praise and a kind of complaint the model has never met, in English.
    unseen, unseen_untrained, unseen_public = [], [], []
    for (_, a, _), praise in kinds.items():
        for (_, b, _), complaint in kinds.items():
            if (a, b) == ("praise", "complaint"):
                keep = [n for n, r in enumerate(rows) if not set(praise + complaint) & set(r)]
                w = fit(vectors, [rows[n] for n in keep], ratings[keep], direction)
                unseen.append(ordered([vectors[praise].mean(0) @ w], [vectors[complaint].mean(0) @ w]))
                unseen_untrained.append(ordered([untrained[praise].mean()], [untrained[complaint].mean()]))
                unseen_public.append(ordered([public_only[praise].mean()], [public_only[complaint].mean()]))

    return {
        "measured": {
            "public": opinion_measured,
            "english_reviews": len(rows),
            "other_language_sentences": len(other),
            "other_languages": len({languages[s] for s in other}),
            "other_languages_ordered": round(ordered(pick("praise", scores), pick("complaint", scores)), 3),
            "other_languages_topic": round(float(np.mean(on_topic)), 3),
            # Known remarks: the ratings of reviews containing them were used in training.
            "known_english_ordered": round(ordered(*(pick(o, scores, labels["english"]) for o in ("praise", "complaint"))), 3),
            "untrained_known_english_ordered": round(ordered(*(pick(o, untrained, labels["english"]) for o in ("praise", "complaint"))), 3),
            "unseen_english_ordered": round(float(np.mean(unseen)), 3),
            "public_only_unseen_english_ordered": round(float(np.mean(unseen_public)), 3),
            "untrained_other_languages_ordered": round(ordered(pick("praise", untrained), pick("complaint", untrained)), 3),
            "untrained_unseen_english_ordered": round(float(np.mean(unseen_untrained)), 3),
        },
        "sentences": {s: {"score": round(float(scores[n]), 2), "topic": topics[n]} for s, n in index.items()},
    }


@lru_cache(maxsize=1)
def _model() -> dict:
    return json.loads(PATH.read_text(encoding="utf-8"))["sentences"]


@lru_cache(maxsize=2)
def _by_hotel(catalog: Catalog) -> dict[str, list[dict]]:
    grouped = defaultdict(list)
    for r in load_reviews(catalog):
        grouped[r["hotel_id"]].append(r)
    return dict(grouped)


def hotel_insights(catalog: Catalog, hotel_id: str) -> dict | None:
    """The topics guests of one hotel praise and complain about, counted by review, with their own words."""
    reviews = _by_hotel(catalog).get(hotel_id)
    if not reviews:
        return None
    model, mentions = _model(), {"pros": defaultdict(list), "cons": defaultdict(list)}
    for r in reviews:
        seen = set()
        for s in sentences(r["body"]):
            score, topic = model[s]["score"], model[s]["topic"]
            if topic is None or is_fragment(s, r["language"]):
                continue
            side = "pros" if score > PRAISE else "cons" if score < COMPLAINT else None
            if side and (side, topic) not in seen:
                seen.add((side, topic))
                mentions[side][topic].append(
                    {"text": s, "language": r["language"], "rating": r["rating"], "stayed": r["stay_date"]}
                )

    def summary(side: str) -> list[dict]:
        out = []
        for topic, found in sorted(mentions[side].items(), key=lambda kv: (-len(kv[1]), kv[0])):
            quotes = list({q["text"]: q for q in reversed(found)}.values())[::-1]  # one per wording, newest kept
            out.append({"topic": topic, "reviews": len(found), "quotes": quotes[:3]})
        return out[:5]

    return {
        "reviews": len(reviews),
        "average": round(sum(r["rating"] for r in reviews) / len(reviews), 1),
        "languages": len({r["language"].split("-")[0] for r in reviews}),
        "pros": summary("pros"),
        "cons": summary("cons"),
    }


def main() -> None:
    result = train(get_catalog())
    PATH.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result["measured"], indent=2))
    print(Counter(v["topic"] for v in result["sentences"].values()))


if __name__ == "__main__":
    main()
