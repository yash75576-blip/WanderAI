"""Improves the suggestion model with what visitors like and skip, and keeps a new model only when it proves better.

    python -m app.recommender.learning    # tests the whole procedure on simulated visitors, saves data/learning_check.json

Each person's likes and saves are paired with places the same person skipped. Training starts from the dataset's
model and moves it just enough to put the liked place first, while it keeps practising on the dataset. Three people in ten are never trained on. A new model
replaces the current one only if it orders those people's choices better, by more than chance would explain, and still
understands the dataset's travellers. The people are the unit of evidence: one busy visitor cannot decide.
Demo accounts are left out, because their profile is made up. Nothing leaves the server.
"""
import hashlib
import io
import json
import logging
from collections import defaultdict
from pathlib import Path
from threading import Lock

import numpy as np
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from app.models.interaction import Interaction
from app.models.learned_model import LearnedModel
from app.models.preference import Preference
from app.models.user import User
from app.recommender.catalog import Catalog, get_catalog
from app.recommender.engine import Profile
from app.recommender.model import Space, SuggestionModel, base_model, get_model, measure, pairs, split, use_model

LIKES, SKIPS = {"liked_place", "saved_place"}, {"disliked_place"}
DEMO = "%@demo.wanderai.example.com"
CHECK = Path(__file__).resolve().parents[2] / "data" / "learning_check.json"
FIRST_RUN = 50  # choices before the first retraining, and new ones needed before the next
GROWTH = 1.25  # and at least this much more data, so that chance does not get endless attempts
MIN_PEOPLE = 10  # held-out people who both liked and skipped something
MAX_PAIRS = 40  # per person
EPOCHS, RATE, PULL, REPLAY = 12, 0.003, 0.5, 1.0  # PULL draws every weight back towards the dataset's model
CONFIDENCE = 0.99
KEEP = 0.9  # of the score on the dataset's travellers. That score is itself uncertain by about 0.02, so a tighter limit would judge noise.

log = logging.getLogger("uvicorn.error")
busy = Lock()

Pair = tuple  # (Traveller, liked position, skipped position)


def pairs_of(space: Space, history: list[tuple[str, str]], home_city, regions, interests, seed: int = 0) -> list[Pair]:
    """Every liked place against every skipped one, seen as the person was before either choice."""
    position = {}
    chosen: dict[bool, dict[str, int]] = {True: {}, False: {}}
    for n, (event, item) in enumerate(history):
        if item in space.position and event in LIKES | SKIPS:
            position.setdefault(item, n)
            chosen[event in LIKES].setdefault(item, n)
    both = chosen[True].keys() & chosen[False].keys()  # a change of mind says little
    found = []
    for liked in chosen[True].keys() - both:
        for skipped in chosen[False].keys() - both:
            before = [e for e in history[: min(position[liked], position[skipped])] if e[1] not in (liked, skipped)]
            found.append((liked, skipped, before))
    found.sort(key=lambda f: f[:2])
    if len(found) > MAX_PAIRS:
        found = [found[n] for n in np.random.default_rng(seed).choice(len(found), MAX_PAIRS, replace=False)]
    return [(space.traveller(b, home_city, regions, interests), space.position[a], space.position[c]) for a, c, b in found]


def collect(db, space: Space) -> dict[int, list[Pair]]:
    """Pairs per person, from real accounts only."""
    history = defaultdict(list)
    rows = db.execute(
        select(Interaction.user_id, Interaction.interaction_type, Interaction.place_id)
        .join(User).where(User.email.not_like(DEMO), Interaction.place_id.is_not(None))
        .order_by(Interaction.user_id, Interaction.created_at, Interaction.id)
    )
    for user_id, event, item in rows:
        history[user_id].append((event, item))
    preferences = {p.user_id: p for p in db.scalars(select(Preference).where(Preference.user_id.in_(list(history))))}
    people = {}
    for user_id, events in history.items():
        p = preferences.get(user_id)
        profile = Profile.from_app(
            {"preferred_categories": p.preferred_categories, "preferred_locations": p.preferred_locations, "budget_min": p.budget_min,
             "budget_max": p.budget_max, "metadata": p.extra_data} if p else None,
            events,
        )
        if found := pairs_of(space, events, profile.home_city, profile.regions, profile.interests, user_id):
            people[user_id] = found
    return people


def held_out(user_id: int) -> bool:
    """The same three people in ten every time."""
    return hashlib.sha256(f"held out {user_id}".encode()).digest()[0] < 77


def tune(base: SuggestionModel, people: list[list[Pair]], practice: list = (), seed: int = 0) -> SuggestionModel:
    """Adam from the dataset's weights. Each person counts equally, however much they clicked."""
    rng = np.random.default_rng(seed)
    start = {k: v.astype(float) for k, v in base.w.items()}
    model = SuggestionModel(base.space, {k: v.copy() for k, v in start.items()})
    m, v2 = ({k: np.zeros_like(v) for k, v in start.items()} for _ in range(2))
    step = 0
    for _ in range(EPOCHS):
        drawn = [p[n] for p in people for n in rng.integers(len(p), size=8)]
        order = rng.permutation(len(drawn))
        for first in range(0, len(order), 64):
            _, grads = model.choice_gradients([drawn[n] for n in order[first : first + 64]])
            if practice:  # old examples, so that new ones do not push out what the model already knows
                _, old = model.gradients([practice[n] for n in rng.integers(len(practice), size=64)])
                grads = {k: g + REPLAY * old[k] for k, g in grads.items()}
            step += 1
            for k, g in grads.items():
                m[k] = 0.9 * m[k] + 0.1 * g
                v2[k] = 0.999 * v2[k] + 0.001 * g * g
                model.w[k] -= RATE * m[k] / (1 - 0.9**step) / (np.sqrt(v2[k] / (1 - 0.999**step)) + 1e-8)
                model.w[k] -= RATE * PULL * (model.w[k] - start[k])
    return model


def right(model: SuggestionModel, people: list[list[Pair]]) -> np.ndarray:
    """For each person, how often the place they liked scores above the one they skipped."""
    out = []
    for found in people:
        wins = []
        for t, liked, skipped in found:
            s = model.scores(t)
            wins.append(0.5 + 0.5 * np.sign(s[liked] - s[skipped]))
        out.append(np.mean(wins))
    return np.array(out)


def compare(base: SuggestionModel, current: SuggestionModel, people: dict[int, list[Pair]], practice: list = (), dataset=None) -> tuple[SuggestionModel | None, dict]:
    """Trains a candidate and judges it on the held-out people. `dataset(model)` is its hit rate on the dataset's travellers."""
    training = [p for user, p in people.items() if not held_out(user)]
    testing = [p for user, p in people.items() if held_out(user)]
    report = {"people": len(people), "training_people": len(training), "test_people": len(testing), "pairs": sum(map(len, people.values()))}
    if len(testing) < MIN_PEOPLE or not training:
        return None, {**report, "accepted": False, "reason": "not enough people"}
    candidate = tune(base, training, practice)
    before, after = right(current, testing), right(candidate, testing)
    gain = after - before
    draws = np.random.default_rng(0).integers(len(gain), size=(4000, len(gain)))
    sure = float(np.quantile(gain[draws].mean(1), 1 - CONFIDENCE))
    report |= {"before": round(float(before.mean()), 3), "after": round(float(after.mean()), 3), "gain_at_least": round(sure, 3)}
    if sure <= 0:
        return None, {**report, "accepted": False, "reason": "not clearly better"}
    if dataset:
        report |= {"dataset_before": dataset(base), "dataset_after": dataset(candidate)}
        if report["dataset_after"] < KEEP * report["dataset_before"]:
            return None, {**report, "accepted": False, "reason": "forgot the dataset"}
    return candidate, {**report, "accepted": True, "reason": "clearly better"}


def dataset_parts(space: Space, catalog: Catalog):
    """Examples to practise on, and a check for forgetting. The dataset's model learned from all of them, the latest places
    included, so the practice covers all of them too. The check is therefore about memory, not accuracy on new travellers."""
    from app.recommender.evaluate import load_profiles

    train, validation, cases = split(space, load_profiles(catalog))
    return pairs(train + validation + cases), lambda model: measure(lambda t, *_: model.scores(t), space, cases)["destination_in_top_5"]


def count_choices(db) -> int:
    return db.scalar(
        select(func.count()).select_from(Interaction).join(User)
        .where(User.email.not_like(DEMO), Interaction.interaction_type.in_(LIKES | SKIPS))
    )


def learn_when_due(sessions, catalog: Catalog) -> dict | None:
    """Runs after a visitor's choice. Almost always it only counts and returns."""
    if not busy.acquire(blocking=False):
        return None
    try:
        with sessions() as db:
            choices = count_choices(db)
            last = db.scalar(select(LearnedModel).order_by(LearnedModel.id.desc()).limit(1))
            done = last.report["choices"] if last else 0
            if choices < done + FIRST_RUN or choices < done * GROWTH:
                return None
            base = base_model(catalog)
            if base is None:
                return None
            people = collect(db, base.space)
            db.rollback()  # hold no connection while training
            model, report = compare(base, get_model(catalog), people, *dataset_parts(base.space, catalog))
            report["choices"] = choices
            if model:
                file = io.BytesIO()
                model.save(file)
                for old in db.scalars(select(LearnedModel).where(LearnedModel.weights.is_not(None))):
                    old.weights = None
            db.add(LearnedModel(accepted=model is not None, report=report, weights=file.getvalue() if model else None))
            db.commit()
            if model:
                use_model(catalog, model)
            log.info("Retrained on visitors' choices: %s", report)
            return report
    except Exception:  # a failed retraining must never disturb the visitor
        log.exception("Retraining failed")
        return None
    finally:
        busy.release()


def load_learned(sessions, catalog: Catalog) -> None:
    """At startup, brings back the last model that visitors' choices improved."""
    try:
        with sessions() as db:
            row = db.scalar(select(LearnedModel).where(LearnedModel.weights.is_not(None)).order_by(LearnedModel.id.desc()).limit(1))
        if row:
            use_model(catalog, SuggestionModel.load(catalog, io.BytesIO(row.weights)))
    except (SQLAlchemyError, RuntimeError, ValueError, KeyError):  # the dataset's model still works
        log.exception("The learned model could not be loaded")


def status(db) -> dict:
    """What the results page says about learning from visitors."""
    last = db.scalar(select(LearnedModel).order_by(LearnedModel.id.desc()).limit(1))
    done = last.report["choices"] if last else 0
    return {
        "choices": count_choices(db),
        "next_at": max(done + FIRST_RUN, int(np.ceil(done * GROWTH))),
        "runs": db.scalar(select(func.count()).select_from(LearnedModel)),
        "accepted": db.scalar(select(func.count()).select_from(LearnedModel).where(LearnedModel.accepted)),
        "last": last.report | {"date": last.created_at.date().isoformat()} if last else None,
    }


# ── Test on simulated visitors ─────────────────────────────────────────────


def simulate(space: Space, base: SuggestionModel, count: int, taste: float, rng: np.random.Generator) -> dict[int, list[Pair]]:
    """Visitors who see good suggestions and like or skip 12 of them. They share a taste the dataset's model does not have,
    as strong as `taste`. At 0 they click at random, so there is nothing to learn."""
    shared = rng.normal(0, 1, int(space.category.max()) + 1)[space.category] + 0.5 * rng.normal(0, 1, len(space.cities))[space.city]
    people = {}
    for n in range(count):
        t = space.traveller([], rng.choice(list(space.cities)), (), rng.choice(list(space.kinds), 2, replace=False))
        shown = rng.choice(np.argsort(-base.scores(t))[:150], 12, replace=False)
        wanted = taste * (shared[shown] - shared[shown].mean()) + (0.3 if taste else 0) * rng.normal(0, 1, 12)
        likes = rng.random(12) < 1 / (1 + np.exp(-wanted))
        history = [("liked_place" if like else "disliked_place", space.ids[i]) for i, like in zip(shown, likes)]
        home = list(space.cities)[t.home_city]
        names = list(space.kinds)
        if found := pairs_of(space, history, home, (), {names[k] for k in t.interests}, n):
            people[int(rng.integers(1 << 40))] = found
    return people


def main() -> None:
    catalog = get_catalog()
    base = base_model(catalog)
    parts, rounds, results = dataset_parts(base.space, catalog), 40, []
    for taste, label in ((1.0, "share a clear taste"), (0.0, "click at random")):
        for count in (40, 100, 200):
            reports = [  # these seeds were not used while choosing the settings
                compare(base, base, simulate(base.space, base, count, taste, np.random.default_rng([7000 + n, count])), *parts)[1]
                for n in range(rounds)
            ]
            judged = [r for r in reports if "after" in r]
            row = {
                "visitors": count, "behaviour": label, "rounds": rounds, "accepted": sum(r["accepted"] for r in reports),
                "before": round(float(np.mean([r["before"] for r in judged])), 3), "after": round(float(np.mean([r["after"] for r in judged])), 3),
                "forgot_dataset": sum(r["reason"] == "forgot the dataset" for r in reports),
            }
            results.append(row)
            print(row, flush=True)
    CHECK.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
