from datetime import date
from decimal import Decimal
from itertools import permutations

import numpy as np
import pytest

from app.planner import LATE, PACE, Days, PlanError, day_routes, make_plan, timetable
from app.recommender.catalog import get_catalog
from app.recommender.engine import Profile, Recommender

FRIDAY = date(2027, 1, 1)


@pytest.fixture(scope="module")
def engine():
    return Recommender(get_catalog())


def city_id(engine, name):
    return engine.catalog.match_city(name).id


def activities(engine, name, count):
    return [i for i in engine.catalog.items.values() if i.city.name == name and i.type == "poi"][:count]


def fits(route, base, weekday, pace):
    stops, back = timetable(route, base, pace)
    return back <= PACE[pace][1] and all(
        weekday not in s["item"].closed_days and s["end"] <= (s["item"].closes or 24 * 60) for s in stops
    )


@pytest.mark.parametrize("name, weekday, pace", [("Jaipur", 0, "balanced"), ("Kochi", 6, "packed"), ("Dubai", 5, "relaxed")])
def test_day_search_agrees_with_trying_every_order(engine, name, weekday, pace):
    items, base = activities(engine, name, 6), engine.catalog.match_city(name)
    routes = day_routes(items, base, weekday, pace)
    for mask in range(1, 1 << len(items)):
        chosen = [i for n, i in enumerate(items) if mask >> n & 1]
        possible = any(fits(list(p), base, weekday, pace) for p in permutations(chosen))
        assert (routes.travel[mask] < LATE) == possible


def test_combining_days_agrees_with_trying_every_split(engine):
    items, base = activities(engine, "Jaipur", 6), engine.catalog.match_city("Jaipur")
    days = [day_routes(items, base, w, "relaxed") for w in (0, 1)]
    value, cost = np.array([0.5, 0.9, 0.7, 1.0, 0.6, 0.8]), np.array([5, 9, 3, 8, 2, 7])
    total = lambda mask, numbers: sum(n for bit, n in enumerate(numbers) if mask >> bit & 1)
    for budget in (None, 0, 12):
        plan = Days(days, cost, budget).best(value)
        options = [
            total(a | b, value) - 0.001 * (days[0].travel[a] + days[1].travel[b])
            for a in range(64) for b in range(64)
            if not a & b and max(days[0].travel[a], days[1].travel[b]) < LATE and (budget is None or total(a | b, cost) <= budget)
        ]
        assert plan[0] & plan[1] == 0
        assert total(plan[0] | plan[1], value) - 0.001 * sum(d.travel[m] for d, m in zip(days, plan)) == pytest.approx(max(options))


@pytest.mark.parametrize("name", ["Jaipur", "Munnar", "Kyoto"])
def test_plan_respects_hours_closed_days_and_budget(engine, name):
    free = make_plan(engine, Profile(), city_id(engine, name), FRIDAY, 3, travellers=2)
    budget = (free["total"] * Decimal("0.8")).quantize(Decimal(1))
    for plan in (free, make_plan(engine, Profile(), city_id(engine, name), FRIDAY, 3, travellers=2, budget=budget)):
        seen = [s["item"].id for d in plan["days"] for s in d["stops"]]
        assert seen and len(seen) == len(set(seen))
        for day in plan["days"]:
            assert fits([s["item"] for s in day["stops"]], plan["hotel"].item, day["date"].weekday(), "balanced")
    assert plan["total"] <= budget


def test_plan_uses_saved_places_and_skips_dismissed_ones(engine):
    items = [i for i in activities(engine, "Jaipur", 15) if FRIDAY.weekday() not in i.closed_days]
    profile = Profile(history=[("saved_place", items[0].id), ("disliked_place", items[1].id)])
    plan = make_plan(engine, profile, city_id(engine, "Jaipur"), FRIDAY, 1, "packed")
    seen = {s["item"].id for s in plan["days"][0]["stops"]}
    assert items[0].id in seen and items[1].id not in seen and plan["hotel"] is None


def test_impossible_budget_is_explained(engine):
    with pytest.raises(PlanError, match="cheapest stay"):
        make_plan(engine, Profile(), city_id(engine, "Jaipur"), FRIDAY, 3, budget=Decimal(10))


def test_plan_api(client, auth_headers):
    cities = client.get("/api/cities", headers=auth_headers).json()
    assert len(cities) == 60
    jaipur = next(c for c in cities if c["name"] == "Jaipur")
    body = {"city_id": jaipur["id"], "start_date": "2027-01-01", "days": 2}
    plan = client.post("/api/plans", json=body, headers=auth_headers).json()
    assert len(plan["days"]) == 2 and plan["currency"] == "INR" and plan["days"][0]["stops"]
    assert client.post("/api/plans", json={**body, "days": 9}, headers=auth_headers).status_code == 422
    assert client.post("/api/plans", json={**body, "city_id": "x"}, headers=auth_headers).json()["detail"].startswith("Choose")


def test_home_city_shapes_a_new_travellers_suggestions(client, auth_headers):
    cities = client.get("/api/cities", headers=auth_headers).json()
    kochi = next(c["id"] for c in cities if c["name"] == "Kochi")
    client.put("/api/preferences", json={"metadata": {"home_city": kochi}}, headers=auth_headers)
    found = client.post("/api/recommendations", json={}, headers=auth_headers).json()["recommendations"]
    assert sum(r["region"] == "South India" for r in found) >= 8
    likely = client.get("/api/cities/likely", params={"home": kochi}, headers=auth_headers).json()
    assert {c["region"] for c in likely[:5]} == {"South India"}
    client.put("/api/preferences", json={"metadata": {"home_city": "nowhere"}}, headers=auth_headers)
    assert client.post("/api/recommendations", json={}, headers=auth_headers).status_code == 200


def test_fairest_group_plan_agrees_with_trying_every_split(engine):
    items, base = activities(engine, "Jaipur", 6), engine.catalog.match_city("Jaipur")
    days = [day_routes(items, base, w, "relaxed") for w in (0, 1)]
    cost = np.array([5, 9, 3, 8, 2, 7])
    value = np.array([[1.0, 0.1, 0.1, 0.9, 0.2, 0.3], [0.1, 1.0, 0.2, 0.1, 0.9, 0.1], [0.3, 0.2, 1.0, 0.1, 0.1, 0.8]])
    worth = lambda mask: np.array([sum(v for n, v in enumerate(row) if mask >> n & 1) for row in value])
    possible = {
        a | b for a in range(64) for b in range(64) if not a & b and max(days[0].travel[a], days[1].travel[b]) < LATE
        and sum(c for n, c in enumerate(cost) if (a | b) >> n & 1) <= 14
    }
    best = np.max([worth(m) for m in possible], 0)
    a, b = Days(days, cost, 14).best(value)
    assert a | b in possible
    assert (worth(a | b) / best).min() >= max((worth(m) / best).min() for m in possible) - 0.0101


def test_group_plan_api(client, auth_headers):
    trip = {"city_id": get_catalog().match_city("Jaipur").id, "start_date": "2027-01-01", "days": 2, "travellers": 1}
    group = [{"name": "Asha", "interests": ["museum"]}, {"name": "Ravi", "interests": ["food", "nature"]}]
    plan = client.post("/api/plans", json=trip | {"companions": group}, headers=auth_headers).json()
    assert [g["name"] for g in plan["group"]] == ["You", "Asha", "Ravi"] and plan["rooms"] == 2
    assert all(0 < g["share"] <= 1.0001 for g in plan["group"])
    bad = [{"name": "X", "interests": ["sleeping"]}]
    assert client.post("/api/plans", json=trip | {"companions": bad}, headers=auth_headers).status_code == 422
