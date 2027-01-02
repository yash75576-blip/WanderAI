import json
from pathlib import Path

import numpy as np
import pytest
from sqlalchemy.orm import sessionmaker

from app.core.database import get_db
from app.main import app
from app.recommender import learning
from app.recommender.catalog import get_catalog
from app.recommender.model import Space, SuggestionModel, base_model, get_model, use_model

EDITS = json.loads((Path(__file__).resolve().parents[1] / "data" / "plan_edits.json").read_text(encoding="utf-8"))
CATALOG = get_catalog()
JAIPUR = next(c.id for c in CATALOG.cities.values() if c.name == "Jaipur")


@pytest.fixture()
def demo(client):
    return {"Authorization": f"Bearer {client.post('/api/auth/demo').json()['access_token']}"}


@pytest.fixture()
def plan(client, demo):
    return client.post("/api/plans", headers=demo, json={"city_id": JAIPUR, "start_date": "2027-01-01", "days": 3, "travellers": 2}).json()


def ids(plan):
    return [[s["place"]["id"] for s in d["stops"]] for d in plan["days"]]


def edit(client, headers, plan, **what):
    hotel = plan["hotel"] and plan["hotel"]["id"]
    return client.post("/api/plans/edit", headers=headers, json={"request": plan["request"], "days": ids(plan), "hotel_id": hotel, "today": "2026-12-26", **what})


def cost(day):
    return sum(float(s["place"]["cost"]) for s in day["stops"])


def holds(check: str, before: dict, reply) -> bool:
    if check == "refused":
        return reply.status_code == 422
    if reply.status_code != 200:
        return False
    after, (kind, *rest) = reply.json(), check.split()
    names = {s["place"]["name"]: n for n, d in enumerate(after["days"], 1) for s in d["stops"]}
    if kind == "cheaper" and rest == ["hotel"]:
        return float(after["hotel"]["cost"]) < float(before["hotel"]["cost"])
    if kind in ("cheaper", "empty"):
        n = int(rest[0]) - 1
        others = all(ids(before)[d] == ids(after)[d] for d in range(3) if d != n)
        return others and (cost(after["days"][n]) < cost(before["days"][n]) if kind == "cheaper" else not after["days"][n]["stops"])
    if kind == "gone":
        return " ".join(rest) not in names
    if kind == "has":
        return names.get(" ".join(rest[:-1])) == int(rest[-1])
    if kind == "none":
        return not any(rest[0] in CATALOG.items[i].kinds for d in ids(after) for i in d)
    if kind in ("starts", "ends"):
        hours, minutes = map(int, rest[1].split(":"))
        return after["request"]["hours"].get(str(int(rest[0]) - 1), [0, 0])[kind == "ends"] == hours * 60 + minutes
    return {"days": len(after["days"]), "people": after["request"]["travellers"]}[kind] == int(rest[0]) if kind != "total" else (
        float(after["costs"]["total"]) <= int(rest[0]))


def test_typed_changes_do_what_was_asked(client, demo, plan):
    requests = EDITS["used_while_writing"] + EDITS["new"]
    assert [text for text, check in requests if not holds(check, plan, edit(client, demo, plan, text=text))] == []


def test_replacing_a_stop_keeps_the_other_days(client, demo, plan):
    stop = ids(plan)[1][1]
    after = edit(client, demo, plan, replace=stop).json()
    assert stop not in sum(ids(after), []) and ids(after)[0] == ids(plan)[0] and ids(after)[2] == ids(plan)[2]
    assert after["hotel"]["id"] == plan["hotel"]["id"] and after["notes"]
    # The replaced stop stays away after the next change too.
    assert stop not in sum(ids(edit(client, demo, after, text="change day 2").json()), [])


def test_edits_reject_plans_that_do_not_fit_together(client, demo, plan):
    assert client.post("/api/plans/edit", headers=demo, json={"request": plan["request"], "days": [["nope"]] * 3, "hotel_id": plan["hotel"]["id"], "text": "x", "today": "2026-12-26"}).status_code == 422


def test_save_reopen_change_and_delete(client, demo, plan):
    # A browser turns whole floats into integers, and adds nothing else.
    sent = json.loads(json.dumps(plan), parse_float=lambda x: int(float(x)) if float(x).is_integer() else float(x))
    trip = client.post("/api/trips", headers=demo, json={"plan": sent, "title": " Winter "}).json()
    assert trip["title"] == "Winter" and trip["days"] == 3 and trip["share_token"] is None
    stored = client.get(f"/api/trips/{trip['id']}", headers=demo).json()
    assert ids(stored["plan"]) == ids(plan)
    changed = edit(client, demo, stored["plan"], text="remove day 2").json()
    assert client.patch(f"/api/trips/{trip['id']}", headers=demo, json={"plan": changed}).json()["days"] == 2
    assert [t["id"] for t in client.get("/api/trips", headers=demo).json()] == [trip["id"]]
    assert client.delete(f"/api/trips/{trip['id']}", headers=demo).status_code == 204
    assert client.get(f"/api/trips/{trip['id']}", headers=demo).status_code == 404


def test_only_genuine_plans_of_the_same_person_are_saved(client, demo, auth_headers, plan):
    fake = json.loads(json.dumps(plan))
    fake["days"][0]["stops"][0]["place"]["name"] = "Buy my product"
    assert client.post("/api/trips", headers=demo, json={"plan": fake}).status_code == 422
    assert client.post("/api/trips", headers=demo, json={"plan": {}}).status_code == 422
    assert client.post("/api/trips", headers=auth_headers, json={"plan": plan}).status_code == 422
    trip = client.post("/api/trips", headers=demo, json={"plan": plan}).json()
    for method, path in (("get", ""), ("delete", ""), ("post", "/share"), ("delete", "/share")):
        assert getattr(client, method)(f"/api/trips/{trip['id']}{path}", headers=auth_headers).status_code == 404


def test_shared_link_shows_the_trip_and_nothing_personal(client, demo):
    request = {"city_id": JAIPUR, "start_date": "2027-01-01", "days": 2, "companions": [{"name": "Zubeida", "interests": ["food"]}]}
    plan = client.post("/api/plans", headers=demo, json=request).json()
    trip = client.post("/api/trips", headers=demo, json={"plan": plan}).json()
    token = client.post(f"/api/trips/{trip['id']}/share", headers=demo).json()["share_token"]
    reply = client.get(f"/api/shared/{token}")
    assert ids(reply.json()) == ids(plan)
    assert [w for w in ("Zubeida", "Demo", '"request"', "signature", "@", "share_token") if w in reply.text] == []
    assert all(not s["place"]["matchReasons"] for d in reply.json()["days"] for s in d["stops"])
    client.delete(f"/api/trips/{trip['id']}/share", headers=demo)
    assert client.get(f"/api/shared/{token}").status_code == 404
    assert client.post(f"/api/trips/{trip['id']}/share", headers=demo).json()["share_token"] != token


def test_choice_gradients_match_finite_differences():
    space = Space(CATALOG)
    model = SuggestionModel.create(space, 4, np.random.default_rng(0))
    model.w["match"] += 0.3
    names = list(space.kinds)
    batch = [(space.traveller([("like", space.ids[n])], list(space.cities)[n], ("South India",), names[:2]), n + 5, n + 90) for n in range(4)]
    _, grads = model.choice_gradients(batch)
    for name, weights in model.w.items():
        spot = np.unravel_index(np.abs(grads[name]).argmax(), weights.shape)
        original, losses = weights[spot], []
        for nudge in (1e-5, -1e-5):
            weights[spot] = original + nudge
            losses.append(model.choice_gradients(batch)[0])
        weights[spot] = original
        assert (losses[0] - losses[1]) / 2e-5 == pytest.approx(grads[name][spot], rel=1e-3)


def test_pairs_hide_both_places_and_everything_later():
    space = Space(CATALOG)
    a, b, c = space.ids[:3]
    history = [("liked_place", c), ("viewed_place", a), ("liked_place", a), ("disliked_place", b), ("viewed_place", c)]
    found = {(liked, skipped): t.history for t, liked, skipped in learning.pairs_of(space, history, None, (), ())}
    assert found == {(2, 1): [], (0, 1): [2]}


def test_learning_accepts_a_shared_taste_and_survives_a_restart(client):
    from app.models import Interaction, LearnedModel, User
    TestingSessionLocal = sessionmaker(next(app.dependency_overrides[get_db]()).get_bind())

    base = base_model(CATALOG)
    ids_ = base.space.ids
    nature = [i for i in ids_ if "nature" in CATALOG.items[i].kinds][:30]
    nights = [i for i in ids_ if "nightlife" in CATALOG.items[i].kinds][:30]
    rng = np.random.default_rng(1)
    try:
        with TestingSessionLocal() as db:
            for n in range(60):
                user = User(name="x", email=f"{n}@example.com")
                db.add(user)
                db.flush()
                for kind, places in (("liked_place", nature), ("disliked_place", nights)):
                    db.add_all(Interaction(user_id=user.id, interaction_type=kind, place_id=str(p)) for p in rng.choice(places, 3, replace=False))
            demo = User(name="d", email="1@demo.wanderai.example.com")
            db.add(demo)
            db.flush()
            db.add(Interaction(user_id=demo.id, interaction_type="liked_place", place_id=ids_[0]))
            db.commit()
            assert learning.count_choices(db) == 360  # the demo's like is left out
        report = learning.learn_when_due(TestingSessionLocal, CATALOG)
        assert report["accepted"], report
        assert get_model(CATALOG) is not base
        assert learning.learn_when_due(TestingSessionLocal, CATALOG) is None  # nothing new since
        t = base.space.traveller([])
        learned = get_model(CATALOG).scores(t)
        use_model(CATALOG, None)
        learning.load_learned(TestingSessionLocal, CATALOG)
        assert np.allclose(get_model(CATALOG).scores(t), learned, atol=1e-4)
        with TestingSessionLocal() as db:
            assert learning.status(db)["accepted"] == 1 and db.query(LearnedModel).count() == 1
    finally:
        use_model(CATALOG, None)


def test_learning_refuses_random_clicks():
    base = base_model(CATALOG)
    people = learning.simulate(base.space, base, 60, 0.0, np.random.default_rng(5))
    assert not learning.compare(base, base, people)[1]["accepted"]


def test_a_swap_between_places_with_the_same_name_says_so():
    from datetime import date

    from app.recommender.catalog import get_catalog
    from app.trip_edit import State, describe

    items = get_catalog().items
    dear, cheap, food = items["poi_364cac5a"], items["poi_e68abae6"], next(i for i in items.values() if i.name == "Night Food Bazaar")
    assert dear.name == cheap.name == "Jaipur Bazaar"
    trip = {"travellers": 2, "start_date": date(2027, 1, 1), "hours": {}, "pace": "balanced"}
    note, = describe(State(trip, [[dear, food]], None), State(trip, [[cheap]], None), lambda a: f"₹{a:,.0f}")
    assert note.startswith("Day 1: switched to another place called Jaipur Bazaar (₹50 each instead of ₹2,500) and took out Night Food Bazaar.")
