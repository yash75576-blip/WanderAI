"""Measures the engine on the APS-04 dataset. Run from Backend/:  python -m app.recommender.evaluate

Three tests, because they answer different questions:
1. The 120 shared queries with graded labels: does search return relevant items?
2. Next-place prediction on user histories: does personalisation help?
3. Everyday wording in four languages, written for this project: does the AI model understand requests
   that the word list does not cover? It is small and self-written, so treat it as a sanity check.
"""
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from app.recommender.catalog import Catalog, get_catalog
from app.recommender.engine import DISMISSALS, Profile, Recommender
from app.recommender.query import Intent, parse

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


def evaluate_next_place(catalog: Catalog, profiles: dict[str, Profile], k: int = 10) -> dict:
    """Hide each user's latest new place, rank everything they had not seen, and look for it."""
    engine = Recommender(catalog)
    cases, visible = [], Counter()
    for user_id in sorted(profiles):
        full = profiles[user_id]
        for position in range(len(full.history) - 1, 2, -1):
            event, target = full.history[position]
            past = full.history[:position]
            if event not in DISMISSALS | {"search"} and target not in {i for _, i in past}:
                cases.append((full, past, target))
                visible.update(i for e, i in past if e not in DISMISSALS)
                break

    variants = {
        "Popularity": None,
        "Home city only": lambda p, past: Profile(home_city=p.home_city),
        "Interests only": lambda p, past: Profile(interests=p.interests),
        "History only (what the app has)": lambda p, past: Profile(history=past),
        "Personalised": lambda p, past: Profile(interests=p.interests, home_city=p.home_city, history=past),
    }
    results = []
    for name, build in variants.items():
        hits, reciprocal = [], []
        for full, past, target in cases:
            seen = {i for _, i in past}
            pool = [i for i in catalog.items.values() if i.id not in seen]
            if build is None:
                ranked = sorted((i.id for i in pool), key=lambda i: (-visible[i], i))
            else:
                ranked = [s.item.id for s in engine.rank(pool, Intent(), build(full, past))]
            rank = ranked.index(target) + 1
            hits.append(rank <= k)
            reciprocal.append(1 / rank)
        results.append({"model": name, "hit_rate_at_10": round(mean(hits), 3), "mrr": round(mean(reciprocal), 3)})
    return {"users": len(cases), "metrics": results}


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
    engines = {
        "Hybrid without AI model": Recommender(catalog, use_model=False),
        "Hybrid": Recommender(catalog),
    }
    pool = [i for i in catalog.items.values() if i.type == "poi"]
    metrics = []
    for name, engine in engines.items():
        by_language = defaultdict(list)
        for category, *texts in WORDING:
            for language, text in zip(("en", "hi", "ta", "ml"), texts):
                top = engine.rank(pool, parse(catalog, text))[:k]
                by_language[language].append(sum(category in s.item.kinds for s in top) / k)
        metrics.append(
            {
                "model": name,
                "precision": round(mean(p for rows in by_language.values() for p in rows), 3),
                "by_language": {code: round(mean(rows), 3) for code, rows in by_language.items()},
            }
        )
    return {"requests": len(WORDING) * 4, "metrics": metrics}


def main() -> None:
    catalog = get_catalog()
    profiles = load_profiles(catalog)
    report = {"search": evaluate_queries(catalog, profiles), "next_place": evaluate_next_place(catalog, profiles)}
    report["wording"] = evaluate_wording(catalog)
    REPORT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
