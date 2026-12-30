"""Teaches the review model good from bad on real guest reviews, so it can judge remarks it has never met.

    python -m app.recommender.review_training    # downloads 137 MB once, trains, saves data/opinion.npz

Source: Booking.com's own research dataset of English reviews from 2023. Guests wrote what they liked and what
they disliked in separate boxes, so every sentence comes with a label from the person who wrote it. A logistic
regression learns that label from the language model's sentence vectors. Hotels in the test file are not in the
training file. Only the learned weights are kept in this project. No review is stored or shown.
"""
import csv
import hashlib
import html
import json
import random
import sys
import urllib.request

import numpy as np

from app.recommender.reviews import DATA, OPINION, OPPOSITES, sentences
from app.recommender.semantic import Encoder

SOURCE = "https://huggingface.co/datasets/Booking-com/accommodation-reviews/resolve/e72374fb655787f842e1479624f8e1ee00b189bd/rectour24/"
FILES = {  # the publisher's validation file is large enough to train on, and its full training file is 554 MB
    "val_reviews.csv": "29c91235e813ccfb98494a017b9f4058d3cb4ecf459108a2202deb482938915e",
    "test_reviews.csv": "a570ba76e03f840894dc1657d40bed7133774d7210b86ac638c7c5f0b5d70e10",
}
FOLDER = DATA / "external"  # not part of the repository
TRAINING, HELD_BACK, TESTING = 24000, 4000, 4000
SCALE = 10  # sentence vectors are short, so this keeps one penalty suitable for all weights
PENALTIES = (1, 3, 10, 30, 100)


def download() -> None:
    FOLDER.mkdir(exist_ok=True)
    for name, expected in FILES.items():
        target = FOLDER / name
        if not target.is_file():
            print(f"Downloading {name}", file=sys.stderr)
            partial = target.with_suffix(".part")
            urllib.request.urlretrieve(SOURCE + name, partial)
            with partial.open("rb") as file:
                if hashlib.file_digest(file, "sha256").hexdigest() != expected:
                    raise RuntimeError(f"{name} does not match its expected checksum")
            partial.replace(target)


def load(name: str) -> list[tuple[str, int, str]]:
    """Every sentence of 3 to 40 words, with 1 for liked or 0 for disliked, and its hotel."""
    rows = []
    with (FOLDER / name).open(encoding="utf-8", newline="") as file:
        for r in csv.DictReader(file):
            for label, column in ((1, "review_positive"), (0, "review_negative")):
                for s in sentences(html.unescape(r[column] or "").replace("\n", ". ")):
                    if 3 <= len(s.split()) <= 40:
                        rows.append((s, label, r["accommodation_id"]))
    return rows


def choose(rows, count: int, rng: random.Random, skip: set[str]) -> list[tuple[str, int, str]]:
    """Equal numbers of liked and disliked sentences, never the same wording twice."""
    chosen, taken = [], [0, 0]
    for row in rng.sample(rows, len(rows)):
        key = row[0].lower()
        if key not in skip and taken[row[1]] < count // 2:
            skip.add(key)
            taken[row[1]] += 1
            chosen.append(row)
    return chosen


def fit_logistic(x: np.ndarray, y: np.ndarray, penalty: float) -> np.ndarray:
    """Newton's method. The last weight is the constant."""
    x = np.c_[x * SCALE, np.ones(len(x))]
    w = np.zeros(x.shape[1])
    for _ in range(12):
        p = 1 / (1 + np.exp(-x @ w))
        curve = (x * (p * (1 - p))[:, None]).T @ x + penalty * np.eye(len(w))
        w += np.linalg.solve(curve, x.T @ (y - p) - penalty * w)
    return np.r_[w[:-1] * SCALE, w[-1]]


def accuracy(scores: np.ndarray, y: np.ndarray) -> float:
    return float(((scores > 0) == (y == 1)).mean())


def main() -> None:
    download()
    rng, used, encoder = random.Random(0), set(), Encoder()
    rows = load("val_reviews.csv")
    hotels = sorted({hotel for *_, hotel in rows})
    held = set(rng.sample(hotels, len(hotels) // 5))  # their sentences only choose the penalty
    held_back = choose([r for r in rows if r[2] in held], HELD_BACK, rng, used)
    training = choose([r for r in rows if r[2] not in held], TRAINING, rng, used)
    testing = choose([r for r in load("test_reviews.csv") if r[2] not in set(hotels)], TESTING, rng, used)

    def embed(texts: list[str]) -> np.ndarray:
        order = sorted(range(len(texts)), key=lambda n: len(texts[n]))
        out = np.zeros((len(texts), 384))
        for start in range(0, len(order), 64):
            part = order[start : start + 64]
            out[part] = encoder.encode([f"query: {texts[n]}" for n in part])
        return out

    (xa, ya), (xb, yb), (xc, yc) = (
        (embed([r[0] for r in part]), np.array([r[1] for r in part])) for part in (training, held_back, testing)
    )
    centre = xa.mean(0)
    fits = {p: fit_logistic(xa - centre, ya, p) for p in PENALTIES}
    judge = lambda w, x: (x - centre) @ w[:-1] + w[-1]
    penalty = max(PENALTIES, key=lambda p: accuracy(judge(fits[p], xb), yb))
    weights = fits[penalty]
    good, bad = (embed([pair[side] for pair in OPPOSITES]).mean(0) for side in (0, 1))
    measured = {
        "training_sentences": len(training), "test_sentences": len(testing), "test_hotels": len({r[2] for r in testing}),
        "accuracy": round(accuracy(judge(weights, xc), yc), 3),
        "untrained_accuracy": round(accuracy((xc - centre) @ (good - bad), yc), 3),
        "penalty": penalty,
    }
    np.savez_compressed(OPINION, weights=weights.astype(np.float32), measured=json.dumps(measured))
    print(json.dumps(measured, indent=2))


if __name__ == "__main__":
    main()
