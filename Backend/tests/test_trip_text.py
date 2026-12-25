import json
from datetime import date
from decimal import Decimal

import pytest

from app.planner import make_plan
from app.recommender.catalog import get_catalog
from app.recommender.engine import Profile, Recommender
from app.recommender.query import kinds_for
from app.recommender.semantic import BACKEND
from app.trip_text import read_trip

TODAY = date(2026, 12, 25)
SENTENCES = json.loads((BACKEND / "data" / "trip_sentences.json").read_text(encoding="utf-8"))["sentences"]


def read(text):
    return read_trip(get_catalog(), text, TODAY)


@pytest.mark.parametrize("expected", SENTENCES, ids=lambda s: s["text"][:30])
def test_reads_the_sentences_written_in_advance(expected):
    trip = read(expected["text"])
    for name, wanted in expected.items():
        if name in ("themes", "avoid"):
            assert set(wanted) <= set(getattr(trip, name))
        elif name == "city":
            assert (trip.city and trip.city.name) == wanted
        elif name == "start":
            assert trip.start.isoformat() == wanted
        elif name != "text":
            assert getattr(trip, name) == wanted


@pytest.mark.parametrize("text, name, wanted", [
    ("jaipur 3d 15k", "days", 3),
    ("We're 2 couples visiting Udaipur 26-29 Dec", "travellers", 4),
    ("Trip to Delhi in 2027 for 3 days", "budget", None),
    ("I'm turning 30 and want 3 days in Jodhpur", "budget", None),
    ("3 days in Jaipur. Budget: Rs. 15,000/-", "budget", Decimal(15000)),
    ("3 male friends in Goa for 2 days", "travellers", 3),
    ("2 days in Mumbai with 2 kids aged 5 and 8", "travellers", 4),
    ("Varanasi, no temples, 2 days", "avoid", ["religious"]),
    ("Agra 31 Feb 2 days", "start", None),
    ("0 days in Agra", "days", None),
    ("3 male travellers", "city", None),
    ("99999999999999 rupees in Agra", "budget", None),
])
def test_reads_messy_sentences(text, name, wanted):
    assert getattr(read(text), name) == wanted


def test_plan_follows_the_themes():
    engine = Recommender(get_catalog())
    city = engine.catalog.match_city("Jaipur").id
    count = lambda plan, theme: sum(bool(s["item"].kinds & kinds_for(theme)) for d in plan["days"] for s in d["stops"])
    plain = make_plan(engine, Profile(), city, date(2027, 1, 1), 2)
    family = make_plan(engine, Profile(), city, date(2027, 1, 1), 2, themes=frozenset({"family"}))
    calm = make_plan(engine, Profile(), city, date(2027, 1, 1), 2, avoid=frozenset({"crowded"}))
    assert count(family, "family") >= count(plain, "family") and count(family, "family") > 0
    assert count(calm, "crowded") == 0


def test_sentence_api(client, auth_headers):
    ask = lambda body: client.post("/api/plans/read", json=body, headers=auth_headers)
    trip = ask({"text": "3 days in Jaipur under ₹15,000 with kids", "today": "2026-12-25"}).json()
    assert (trip["days"], trip["budget"], trip["travellers"], trip["themes"]) == (3, "15000", 4, ["family"])
    notes, start = trip.pop("notes"), trip.pop("start_date")
    assert notes and start is None
    details = {k: v for k, v in trip.items() if v is not None} | {"start_date": "2027-01-01", "budget": "60000"}
    assert client.post("/api/plans", json=details, headers=auth_headers).status_code == 200
    assert client.post("/api/plans", json=details | {"themes": ["nonsense"]}, headers=auth_headers).status_code == 422
    assert ask({"text": "", "today": "2026-12-25"}).status_code == 422
    assert client.post("/api/plans/read", json={"text": "Agra", "today": "2026-12-25"}).status_code == 401
