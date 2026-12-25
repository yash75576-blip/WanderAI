"""Loads the APS-04 travel dataset (read-only) into memory."""
import math
import re
import sqlite3
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

DEFAULT_DB = Path(__file__).resolve().parents[2] / "data" / "APS-04.db"

STOPWORDS = set(
    "a an and are as at be by for from in into is it its me my near of on or our over some that the "
    "their this to under up with worth i im we want need looking find show place places".split()
)


def tokenize(text: str) -> list[str]:
    """Split on anything that is not a letter, digit or combining mark, so Indic words stay whole."""
    text = unicodedata.normalize("NFC", text.lower())
    words = "".join(ch if unicodedata.category(ch)[0] in "LNM" else " " for ch in text).split()
    return [w for w in words if w not in STOPWORDS]


@dataclass
class City:
    id: str
    name: str
    region: str
    lat: float
    lng: float


@dataclass
class Item:
    id: str
    type: str  # hotel | poi | package
    name: str
    city: City
    kinds: set[str]  # searchable concepts: category codes, tags, property type, theme
    category: str
    price: Decimal | None
    currency: str
    quality: float  # 0..1
    description: str
    lat: float
    lng: float
    rating: float | None = None
    stars: int | None = None
    duration_minutes: int | None = None
    # Minutes after midnight, or None when the dataset does not list them.
    opens: int | None = None
    closes: int | None = None
    closed_days: frozenset[int] = frozenset()  # 0 = Monday, like date.weekday()
    tags: list[str] = field(default_factory=list)
    tokens: Counter = field(default_factory=Counter)
    length: int = 0


def distance_km(a: City, b: City) -> float:
    lat1, lat2 = math.radians(a.lat), math.radians(b.lat)
    dlat, dlng = lat2 - lat1, math.radians(b.lng - a.lng)
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlng / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def _minutes(clock: str | None) -> int | None:
    return int(clock[:2]) * 60 + int(clock[3:5]) if clock else None


def _label(value: str) -> str:
    return value.replace("_", " ").title()


class Catalog:
    def __init__(self, path: Path | str = DEFAULT_DB):
        path = Path(path)
        if not path.is_file():
            raise FileNotFoundError(f"Travel dataset not found at {path}")
        self.path = path
        db = self.connect()
        try:
            self._load(db)
        finally:
            db.close()

    def connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(f"{self.path.resolve().as_uri()}?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        return db

    def _load(self, db: sqlite3.Connection) -> None:
        self.cities = {
            r["city_id"]: City(r["city_id"], r["name"], r["region"], r["lat"], r["lng"])
            for r in db.execute("SELECT * FROM cities WHERE status = 'active'")
        }
        codes = {r["category_id"]: r["code"] for r in db.execute("SELECT category_id, code FROM categories")}
        rooms = defaultdict(list)
        for r in db.execute("SELECT hotel_id, name, base_rate, currency FROM hotel_room_types WHERE status = 'active'"):
            rooms[r["hotel_id"]].append(r)

        self.items: dict[str, Item] = {}
        for r in db.execute("SELECT * FROM hotels WHERE status = 'active'"):
            cheapest = min(rooms[r["hotel_id"]], key=lambda x: Decimal(x["base_rate"]), default=None)
            room_names = [x["name"] for x in rooms[r["hotel_id"]]]
            kinds = {"hotel", r["property_type"]}
            if "Family Room" in room_names:
                kinds.add("family_rooms")
            score = r["guest_score"]
            self._add(
                Item(
                    r["hotel_id"], "hotel", r["name"], self.cities[r["city_id"]], kinds,
                    _label(r["property_type"]),
                    Decimal(cheapest["base_rate"]) if cheapest else None,
                    cheapest["currency"] if cheapest else r["base_currency"],
                    (score or 6) / 10, r["description"], r["lat"], r["lng"],
                    rating=round(score / 2, 1) if score else None, stars=r["star_rating"],
                    tags=[f"{r['star_rating']}-star", _label(r["property_type"])],
                ),
                " ".join(room_names),
            )
        for r in db.execute("SELECT * FROM activities_poi WHERE status = 'active'"):
            code, tags = codes[r["category_id"]], [t for t in r["tags"].split(",") if t]
            kinds = {"poi", r["poi_category"], code, *tags}
            if r["accessibility"] == "full":
                kinds.add("accessible")
            self._add(
                Item(
                    r["poi_id"], "poi", r["name"], self.cities[r["city_id"]], kinds,
                    _label(r["poi_category"]), Decimal(r["entry_cost"]), r["currency"],
                    (r["popularity_score"] + r["value_score"]) / 200, r["description"], r["lat"], r["lng"],
                    duration_minutes=r["typical_duration_minutes"], tags=[_label(t) for t in tags],
                    opens=_minutes(r["opens_at"]), closes=_minutes(r["closes_at"]),
                    closed_days=frozenset(int(d) for d in (r["closed_days"] or "").split(",") if d.strip()),
                )
            )
        for r in db.execute("SELECT * FROM tour_packages WHERE status = 'active'"):
            city = self.cities[r["city_id"]]
            self._add(
                Item(
                    r["package_id"], "package", r["name"], city, {"package", r["theme"], r["difficulty"]},
                    _label(r["theme"]), Decimal(r["base_price"]), r["currency"], 0.5, r["description"],
                    city.lat, city.lng, tags=[f"{r['duration_days']} days", _label(r["tier"]), _label(r["difficulty"])],
                )
            )

        self.currencies = {i.city.id: i.currency for i in self.items.values()}
        n = len(self.items)
        self.avg_len = sum(i.length for i in self.items.values()) / n
        frequency = Counter(t for i in self.items.values() for t in i.tokens)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in frequency.items()}

    def _add(self, item: Item, extra: str = "") -> None:
        kinds = " ".join(sorted(item.kinds)).replace("_", " ")
        item.tokens = Counter(tokenize(f"{item.name} {item.city.name} {kinds} {item.description} {extra}"))
        item.length = sum(item.tokens.values())
        self.items[item.id] = item

    def bm25(self, terms: list[str], item: Item) -> float:
        length = 0.25 + 0.75 * item.length / self.avg_len
        return sum(
            self.idf[t] * item.tokens[t] * 2.2 / (item.tokens[t] + 1.2 * length) for t in set(terms) if t in item.tokens
        )

    def match_city(self, name: str) -> City | None:
        wanted = re.sub(r"\W+", " ", name.lower()).strip()
        return next((c for c in self.cities.values() if c.name.lower() == wanted), None)


@lru_cache(maxsize=2)
def get_catalog(path: str | None = None) -> Catalog:
    return Catalog(path or DEFAULT_DB)
