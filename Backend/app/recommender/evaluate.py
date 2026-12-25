"""Measures the engine on the APS-04 dataset. Run from Backend/:  python -m app.recommender.evaluate

Four tests, because they answer different questions:
1. The 120 shared queries with graded labels: does search return relevant items?
2. Next-place prediction on user histories: does personalisation help?
3. Everyday wording in four languages, written for this project: does the AI model understand requests
   that the word list does not cover? It is small and self-written, so treat it as a sanity check.
4. Three-day trips to every city: does the planner fit in more than simple rules do?
"""
import json
import math
import random
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import mean

import numpy as np

from app.recommender.catalog import Catalog, get_catalog
from app.recommender.engine import Profile, Recommender
from app.recommender.model import SETTINGS, Space, Traveller, fit, measure, pairs, split
from app.recommender.query import PLACE_KINDS, Intent, parse
from app.recommender.reviews import PATH as REVIEWS

REPORT = Path(__file__).resolve().parents[2] / "data" / "evaluation.json"
SEEDS = 20


def ndcg(grades: list[int], all_grades: list[int], k: int) -> float:
    def dcg(values):
        return sum((2**g - 1) / math.log2(i + 2) for i, g in enumerate(values[:k]))

    ideal = dcg(sorted(all_grades, reverse=True))
    return dcg(grades) / ideal if ideal else 0.0


def load_profiles(catalog: Catalog) -> dict[str, Profile]:
    db = catalog.connect()
    try:
        profiles = {
            r["user_id"]: Profile(
                interests=set((r["interests"] or "").split(",")) - {""}, home_city=r["home_city_id"]
            )
            for r in db.execute("SELECT u.user_id, home_city_id, interests FROM users u LEFT JOIN user_preferences USING (user_id)")
        }
        for r in db.execute("SELECT * FROM user_interactions ORDER BY occurred_at, interaction_id"):
            profiles[r["user_id"]].history.append((r["interaction_type"], r["entity_id"]))
        return profiles
    finally:
        db.close()


def evaluate_queries(catalog: Catalog, profiles: dict[str, Profile]) -> dict:
    engine, items = Recommender(catalog), catalog.items
    without_model = Recommender(catalog, use_model=False)
    if engine.index is None:
        raise SystemExit("Download the model first: python -m app.recommender.semantic")
    db = catalog.connect()
    labels: dict[str, dict[str, int]] = defaultdict(dict)
    for r in db.execute("SELECT query_id, entity_id, grade FROM eval_relevance_labels"):
        labels[r["query_id"]][r["entity_id"]] = r["grade"]
    queries = db.execute("SELECT * FROM eval_queries ORDER BY query_id").fetchall()
    db.close()

    scores: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for q in queries:
        judged = labels[q["query_id"]]
        k, kind = q["k"], q["target_entity_type"]
        filters = {**json.loads(q["filters_json"]), "entity_type": kind}
        intent = parse(catalog, q["query_text"], filters)
        profile = profiles.get(q["persona_user_id"])
        # Every method ranks the same 30 judged candidates.
        pool = [items[i] for i in sorted(judged)]

        def record(name: str, ranked: list[str]) -> None:
            grades = [judged[i] for i in ranked]
            row = (ndcg(grades, list(judged.values()), k), sum(g >= 2 for g in grades[:k]) / k)
            for group in ("all", kind, q["language"]):
                scores[name][group].append(row)

        for seed in range(SEEDS):
            rng = random.Random(f"{seed}{q['query_id']}")
            shuffled = rng.sample(sorted(judged), len(judged))
            record("Random order", shuffled)
            record("City filter only", sorted(shuffled, key=lambda i: items[i].city.id != q["city_id"]))
        text_only = Intent(terms=intent.terms)
        record("Keyword search", sorted(judged, key=lambda i: (-catalog.bm25(text_only.terms, items[i]), i)))
        meaning = engine.index.similarity(q["query_text"])
        record("AI model only", sorted(judged, key=lambda i: (-meaning[i], i)))
        record("Hybrid without AI model", [s.item.id for s in without_model.rank(pool, intent)])
        record("Hybrid", [s.item.id for s in engine.rank(pool, intent)])
        record("Hybrid + personal", [s.item.id for s in engine.rank(pool, intent, profile)])

    return {
        "queries": len(queries),
        "metrics": [
            {
                "model": name,
                "ndcg": round(mean(r[0] for r in groups["all"]), 3),
                "precision": round(mean(r[1] for r in groups["all"]), 3),
                "ndcg_by_group": {g: round(mean(r[0] for r in rows), 3) for g, rows in groups.items() if g != "all"},
            }
            for name, groups in scores.items()
        ],
    }


def evaluate_next_place(catalog: Catalog, profiles: dict[str, Profile]) -> dict:
    """Hide each traveller's latest new place, then rank everything they had not seen."""
    space = Space(catalog)
    train, validation, test = split(space, profiles)
    # This copy never sees the hidden places, unlike the one the app uses.
    model = fit(space, pairs(train + validation), **SETTINGS)
    popularity = np.bincount([target for _, target, *_ in train + validation], minlength=len(space.items))
    quality = space.quality * 0.01  # breaks ties in the simple rules

    def region_rule(traveller, *_):
        match = space.matches(traveller)
        return match[:, 5] + 0.5 * match[:, 6] + quality

    # The dataset spreads visits evenly over the cities of a traveller's home region, so even knowing the
    # exact chances of "home city", "home region" and "elsewhere" would only score this much.
    city_region = np.zeros(len(space.cities), dtype=int)
    city_region[space.city] = space.region
    seen = train + validation
    p_home = np.mean([space.city[g] == t.home_city for t, g, *_ in seen])
    p_region = np.mean([space.region[g] == city_region[t.home_city] for t, g, *_ in seen]) - p_home

    def best_possible(home: int) -> float:
        near = city_region == city_region[home]
        chance = np.full(len(near), (1 - p_home - p_region) / (~near).sum())
        chance[near] = p_region / max(near.sum() - 1, 1)
        chance[home] = p_home
        return np.sort(chance)[-5:].sum()

    variants = {
        "Most popular places overall": lambda *_: popularity,
        "Traveller's own most visited cities": lambda t, *_: space.matches(t)[:, 0] + quality,
        "Home city, then home region": region_rule,
        "Our model, history only": lambda t, *_: model.scores(Traveller(t.history)),
        "Our model, home city only (new traveller)": lambda t, *_: model.scores(
            Traveller([], t.home_city, t.regions)
        ),
        "Our model": lambda t, *_: model.scores(t),
    }
    return {
        "users": len(test),
        "estimated_limit": round(float(np.mean([best_possible(t.home_city) for t, *_ in test])), 3),
        "training_examples": len(train) + len(validation),
        "metrics": [{"model": name, **measure(score, space, test)} for name, score in variants.items()],
    }


# (expected category, the same request in English, Hindi, Tamil and Malayalam)
WORDING = [
    ("wildlife", "watch elephants and tigers", "हाथी और बाघ देखना है", "யானைகளையும் புலிகளையும் பார்க்க வேண்டும்", "ആനകളെയും കടുവകളെയും കാണണം"),
    ("nightlife", "live music and cocktails", "लाइव संगीत और कॉकटेल", "நேரடி இசை மற்றும் காக்டெய்ல்", "തത്സമയ സംഗീതവും കോക്ടെയിലും"),
    ("shopping", "buy local handicrafts", "स्थानीय हस्तशिल्प खरीदना है", "உள்ளூர் கைவினைப் பொருட்கள் வாங்க", "നാടൻ കരകൗശല വസ്തുക്കൾ വാങ്ങണം"),
    ("wellness", "massage and meditation to relax", "आराम के लिए मालिश और ध्यान", "ஓய்வெடுக்க மசாஜ் மற்றும் தியானம்", "വിശ്രമിക്കാൻ മസാജും ധ്യാനവും"),
    ("food", "taste local dishes and snacks", "स्थानीय व्यंजन और नाश्ता चखना है", "உள்ளூர் உணவு வகைகளை சுவைக்க", "നാടൻ വിഭവങ്ങൾ രുചിക്കണം"),
    ("beach", "swim in the sea and lie on the sand", "समंदर में तैरना और रेत पर लेटना", "கடலில் நீந்தி மணலில் படுக்க", "കടലിൽ നീന്തി മണലിൽ കിടക്കണം"),
]


def evaluate_wording(catalog: Catalog, k: int = 10) -> dict:
    """Share of the top 10 activities that belong to the category the request describes."""
    # Someone with a strong taste for quiet places in South India must still get what they ask for.
    fan = Profile.from_app(
        {"preferred_categories": ["Relaxation", "Culture"], "preferred_locations": ["South India"]},
        [("liked_place", i.id) for i in catalog.items.values() if i.city.name in ("Alleppey", "Munnar")][:10],
    )
    engines = {
        "Hybrid without AI model": (Recommender(catalog, use_model=False), None),
        "Hybrid": (Recommender(catalog), None),
        "Hybrid + personal": (Recommender(catalog), fan),
    }
    pool = [i for i in catalog.items.values() if i.type == "poi"]
    metrics = []
    for name, (engine, profile) in engines.items():
        by_language = defaultdict(list)
        for category, *texts in WORDING:
            for language, text in zip(("en", "hi", "ta", "ml"), texts):
                top = engine.rank(pool, parse(catalog, text), profile)[:k]
                by_language[language].append(sum(category in s.item.kinds for s in top) / k)
        metrics.append(
            {
                "model": name,
                "precision": round(mean(p for rows in by_language.values() for p in rows), 3),
                "by_language": {code: round(mean(rows), 3) for code, rows in by_language.items()},
            }
        )
    return {"requests": len(WORDING) * 4, "metrics": metrics}


def evaluate_planner(catalog: Catalog, days: int = 3) -> dict:
    """The optimiser against two simple ways to fill the same days, on one trip to every city."""
    from app import planner

    start = date(2027, 1, 1)
    totals = defaultdict(lambda: [0, 0.0, 0])  # activities, match, travel minutes
    for city in catalog.cities.values():
        items = [i for i in catalog.items.values() if i.city.id == city.id and i.type == "poi"]
        value = np.array([0.4 + 0.6 * i.quality for i in items])
        weekdays = [(start.weekday() + n) % 7 for n in range(days)]
        routes = [planner.day_routes(items, city, w, "balanced") for w in weekdays]
        sets = planner.Days(routes, np.zeros(len(items), dtype=int), None).best(value)
        plans = {"Our planner": [planner.order(r, items, city, m) for r, m in zip(routes, sets)]}

        def simple(prefer):
            """Always go to the preferred activity that still fits in the day."""
            left, plan = set(range(len(items))), []
            for weekday in weekdays:
                route = []
                while options := [
                    n for n in left if weekday not in items[n].closed_days and _fits([items[r] for r in [*route, n]], city)
                ]:
                    here = items[route[-1]] if route else city
                    route.append(min(options, key=lambda n: prefer(n, here)))
                    left.discard(route[-1])
                plan.append(route)
            return plan

        plans["Best match first"] = simple(lambda n, here: -value[n])
        plans["Nearest first"] = simple(lambda n, here: planner.travel_minutes(here, items[n]))
        for name, plan in plans.items():
            row = totals[name]
            for route in plan:
                stops, _ = planner.timetable([items[n] for n in route], city, "balanced")
                row[0] += len(route)
                row[1] += float(value[route].sum()) if route else 0
                row[2] += sum(s["travel"] for s in stops)
    trips = len(catalog.cities)
    return {
        "trips": trips, "days": days,
        "metrics": [
            {"model": name, "activities": round(n / trips, 1), "match": round(match / trips, 2),
             "travel_minutes_per_activity": round(travel / n, 1)}
            for name, (n, match, travel) in totals.items()
        ],
    }


def evaluate_groups(catalog: Catalog, days: int = 2, size: int = 4, per_city: int = 3) -> dict:
    """Fair group plans against planning for the average or for one person. Everyone gets two random interests."""
    from app import planner

    rng, start = np.random.default_rng(0), date(2027, 1, 1)
    kinds = sorted(PLACE_KINDS | {"heritage", "adventure", "wellness"})
    lowest, mean = defaultdict(list), defaultdict(list)
    for city in catalog.cities.values():
        items = [i for i in catalog.items.values() if i.city.id == city.id and i.type == "poi"]
        routes = [planner.day_routes(items, city, (start.weekday() + n) % 7, "balanced") for n in range(days)]
        trip = planner.Days(routes, np.zeros(len(items), dtype=int), None)
        chosen = lambda value: np.array([sum(trip.best(value)) >> n & 1 for n in range(len(items))])
        for _ in range(per_city):
            wants = [set(rng.choice(kinds, 2, replace=False)) for _ in range(size)]
            value = np.array([
                [0.4 + 0.6 * i.quality + planner.THEME_BONUS * bool(i.kinds & w) for i in items] for w in wants
            ])
            best = np.array([row @ chosen(row) for row in value])
            for name, plan in {
                "Our fair plan": chosen(value), "Best for the average": chosen(value.mean(0)), "Best for one person": chosen(value[0]),
            }.items():
                share = value @ plan / best
                lowest[name].append(share.min())
                mean[name].append(share.mean())
    return {
        "groups": len(catalog.cities) * per_city, "size": size, "days": days,
        "metrics": [
            {"model": name, "least_satisfied": round(float(np.mean(lowest[name])), 3), "average": round(float(np.mean(mean[name])), 3)}
            for name in lowest
        ],
    }


def _fits(route, base) -> bool:
    from app import planner

    stops, back = planner.timetable(route, base, "balanced")
    return back <= planner.PACE["balanced"][1] and stops[-1]["end"] <= (stops[-1]["item"].closes or 24 * 60)


def main() -> None:
    catalog = get_catalog()
    profiles = load_profiles(catalog)
    report = {"search": evaluate_queries(catalog, profiles), "next_place": evaluate_next_place(catalog, profiles)}
    report["wording"] = evaluate_wording(catalog)
    report["planner"] = evaluate_planner(catalog)
    report["groups"] = evaluate_groups(catalog)
    report["reviews"] = json.loads(REVIEWS.read_text(encoding="utf-8"))["measured"]  # measured when it was trained
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
