from decimal import Decimal

import pytest

from app.recommender.catalog import get_catalog
from app.recommender.engine import Profile, Recommender
from app.recommender.evaluate import ndcg
from app.recommender.query import parse


@pytest.fixture(scope="module")
def catalog():
    return get_catalog()


def test_parses_english_request(catalog):
    intent = parse(catalog, "quiet 4-star near the beach with a pool under 8,000 in Shimla")
    assert (intent.city.name, intent.type, intent.stars_min, intent.price_max) == ("Shimla", "hotel", 4, Decimal(8000))
    assert intent.concepts == {"quiet", "beach"}


@pytest.mark.parametrize(
    "text, kind, concepts",
    [
        ("समुद्र तट के पास शांत होटल", "hotel", {"beach", "quiet"}),
        ("कम बजट में परिवार के लिए होटल", "hotel", {"family"}),
        ("கடற்கரைக்கு அருகில் அமைதியான ஹோட்டல்", "hotel", {"beach", "quiet"}),
        ("குடும்பத்திற்கு ஏற்ற மலிவான தங்குமிடம்", "hotel", {"family"}),
        ("ചരിത്ര പ്രാധാന്യമുള്ള സ്ഥലങ്ങൾ", "poi", {"heritage"}),
    ],
)
def test_parses_indian_languages(catalog, text, kind, concepts):
    intent = parse(catalog, text)
    assert (intent.type, intent.concepts) == (kind, concepts)


def test_duration_is_not_a_price(catalog):
    intent = parse(catalog, "heritage fort under 2 hours in Pune")
    assert (intent.duration_max, intent.price_max) == (120, None)


def test_negation(catalog):
    intent = parse(catalog, "beach in Agra, not crowded")
    assert intent.excluded == {"crowded"}
    top = Recommender(catalog).recommend("beach in Agra, not crowded", k=1)[0].item
    assert "beach" in top.kinds and "crowded" not in top.kinds


def test_budget_ignores_other_currencies(catalog):
    results = Recommender(catalog).recommend("hotel in Dubai under 100", k=5)
    assert all(r.item.currency == "AED" for r in results if r.item.city.name == "Dubai")
    assert not any(reason["type"] == "budget" for r in results if r.item.currency != "INR" for reason in r.reasons)


def test_budget_prefers_affordable(catalog):
    top = Recommender(catalog).recommend("hotel in Jaipur under 4000", k=1)[0].item
    assert top.city.name == "Jaipur" and top.price <= 4000


def test_new_user_preferences_shape_results(catalog):
    profile = Profile.from_app({"preferred_categories": ["Nightlife"], "preferred_locations": ["North-East India"]})
    top = Recommender(catalog).recommend(profile=profile, k=1)[0].item
    assert top.city.region == "North East India" and "nightlife" in top.kinds


def test_bad_filters_do_not_crash(catalog):
    assert Recommender(catalog).recommend("beach", {"budget": "abc", "city": "Atlantis", "star_min": None})


def test_ndcg():
    assert ndcg([3, 2, 0], [0, 2, 3], 3) == 1
    assert ndcg([0, 0], [0, 0], 2) == 0


@pytest.mark.parametrize(
    "text, concepts",
    [
        ("A quiet long weekend in the mountains", {"quiet", "nature"}),
        ("Where should I eat in Jaipur?", {"food"}),
        ("Somewhere warm, slow and close to water", {"beach"}),
    ],
)
def test_understands_the_home_page_suggestions(catalog, text, concepts):
    assert parse(catalog, text).concepts == concepts


@pytest.mark.parametrize("text", ["watch elephants and tigers", "யானைகளையும் புலிகளையும் பார்க்க வேண்டும்"])
def test_model_understands_words_outside_the_list(catalog, text):
    engine = Recommender(catalog)
    if engine.index is None:
        pytest.skip("search model not downloaded")
    top = engine.recommend(text, {"entity_type": "poi"}, k=5)
    assert sum("wildlife" in s.item.kinds for s in top) >= 3


def test_a_new_like_changes_what_comes_next(catalog):
    engine = Recommender(catalog)
    south = [("liked_place", next(i.id for i in catalog.items.values() if i.city.name == c)) for c in ("Munnar", "Ooty")]
    camp = next(i for i in catalog.items.values() if i.name == "Elephant Camp" and i.city.name == "Srinagar")
    profile = Profile(regions={"south india"}, history=[*south, ("liked_place", camp.id)])
    top = engine.recommend(profile=profile)
    reason = "Because you liked Elephant Camp in Srinagar"
    assert any(reason == r["text"] for entry in top for r in entry.reasons)
    assert camp.id not in {entry.item.id for entry in top}


def test_a_search_follows_the_request_before_personal_taste(catalog):
    beach_fan = Profile.from_app(
        {"preferred_categories": ["Relaxation"], "preferred_locations": ["South India"]},
        [("liked_place", i.id) for i in catalog.items.values() if i.city.name == "Alleppey"][:5],
    )
    results = Recommender(catalog).recommend("wildlife safari", profile=beach_fan, k=8)
    assert all("wildlife" in entry.item.kinds for entry in results)
