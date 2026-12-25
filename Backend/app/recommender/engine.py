"""Hybrid ranking: structured intent + keywords + meaning + our own trained suggestion model."""
from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

import numpy as np

from app.recommender.catalog import Catalog, Item, distance_km
from app.recommender.model import get_model
from app.recommender.query import APP_CATEGORIES, Intent, kinds_for, parse, region_key
from app.recommender.semantic import get_index

NEARBY_KM = 300
WEIGHTS = {
    "city": 6.0,  # the place asked for
    "concept": 2.0,  # beach, heritage, family...
    "text": 1.0,  # BM25 over names and descriptions
    "meaning": 2.0,  # multilingual embedding similarity
    "limits": 2.0,  # price, stars, duration
    "quality": 0.5,
    "personal": 3.0,  # our trained model's prediction for this traveller
    "recent": 2.0,  # when browsing: similar to one of the last three places liked or saved
    "interest": 0.8,
    "region": 1.0,
}
TASTE = {"personal", "interest", "region"}
KEPT = {"save", "like", "book", "saved_place", "liked_place"}
DISMISSALS = {"dismiss", "disliked_place"}


@dataclass
class Profile:
    interests: set[str] = field(default_factory=set)
    regions: set[str] = field(default_factory=set)
    budget_max: Decimal | None = None
    home_city: str | None = None
    history: list[tuple[str, str]] = field(default_factory=list)  # (event, item id), oldest first

    @classmethod
    def from_app(cls, preferences: dict[str, Any] | None, history: list[tuple[str, str]] = ()) -> "Profile":
        prefs = preferences or {}
        interests: set[str] = set()
        for value in [*prefs.get("preferred_categories", []), *prefs.get("interests", [])]:
            key = value.strip().lower().replace(" ", "_")
            interests |= APP_CATEGORIES.get(key, {key, key.rstrip("s")})
        budget = prefs.get("budget_max")
        return cls(
            interests=interests,
            regions={region_key(r) for r in prefs.get("preferred_locations", [])},
            budget_max=Decimal(budget) if budget else None,
            home_city=(prefs.get("metadata") or {}).get("home_city"),
            history=list(history),
        )


@dataclass
class Scored:
    item: Item
    score: float
    reasons: list[dict[str, str]]


class Recommender:
    def __init__(self, catalog: Catalog, use_model: bool = True):
        self.catalog = catalog
        self.index = get_index(catalog) if use_model else None
        self.model = get_model(catalog)

    def recommend(
        self, query: str | None = None, filters: dict[str, Any] | None = None,
        profile: Profile | None = None, k: int = 12,
    ) -> list[Scored]:
        intent = parse(self.catalog, query, filters)
        pool = [i for i in self.catalog.items.values() if self._allowed(i, intent)]
        ranked = self.rank(pool, intent, profile)
        # With no destination in mind, one city should not fill the page. When just browsing, nor should
        # one category, but a search for wildlife should be free to return only wildlife.
        return ranked[:k] if intent.city else self._spread(ranked, k, mix_categories=not intent.text)

    @staticmethod
    def _allowed(item: Item, intent: Intent) -> bool:
        if intent.type and item.type != intent.type:
            return False
        if intent.category and not item.kinds & intent.category:
            return False
        if intent.city:
            return distance_km(intent.city, item.city) <= NEARBY_KM
        return not intent.region or region_key(item.city.region) == intent.region

    def rank(self, pool: list[Item], intent: Intent, profile: Profile | None = None) -> list[Scored]:
        profile = profile or Profile()
        cities, kept, dismissed = Counter(), {}, set()
        for event, item_id in profile.history:
            item = self.catalog.items.get(item_id)
            if item is None:
                continue
            if event in DISMISSALS:
                dismissed.add(item_id)
                continue
            cities[item.city.id] += 1
            if event in KEPT:
                kept.pop(item_id, None)
                kept[item_id] = item  # keeps the latest last
                dismissed.discard(item_id)
        recent = list(kept.values())[:-4:-1] if not intent.text else []
        personal = self._personal(pool, profile)
        home = self.catalog.cities.get(profile.home_city)

        text = {i.id: self.catalog.bm25(intent.terms, i) for i in pool} if intent.terms else {}
        top_text = max(text.values(), default=0) or 1
        # E5 similarities sit in a narrow band, so average becomes 0 and the best candidate 1.
        meaning = self.index.similarity(intent.text) if self.index and intent.text else {}
        low = float(np.mean([meaning[i.id] for i in pool])) if meaning and pool else 0
        high = max((meaning[i.id] for i in pool), default=0) if meaning else 0

        scored = []
        for item in pool:
            parts: dict[str, float] = {"quality": item.quality}
            reasons: list[dict[str, str]] = []

            def because(kind: str, message: str) -> None:
                reasons.append({"type": kind, "text": message})

            if intent.city:
                if item.city.id == intent.city.id:
                    parts["city"] = 1
                    because("location", f"In {item.city.name}")
                else:
                    km = distance_km(intent.city, item.city)
                    parts["city"] = max(0, 0.3 * (1 - km / NEARBY_KM))
                    because("location", f"In {item.city.name}, about {km:.0f} km from {intent.city.name}")

            if intent.concepts:
                hits = sorted(c for c in intent.concepts if item.kinds & kinds_for(c))
                parts["concept"] = len(hits) / len(intent.concepts)
                if hits:
                    because("semantic", f"Matches {', '.join(h.replace('_', ' ') for h in hits)}")
            if any(item.kinds & kinds_for(c) for c in intent.excluded):
                parts["concept"] = parts.get("concept", 0) - 1
            if text:
                parts["text"] = text[item.id] / top_text
            if high > low:
                parts["meaning"] = max(0.0, (meaning[item.id] - low) / (high - low))
                if parts["meaning"] >= 0.7 and not parts.get("concept"):
                    because("semantic", "Close in meaning to your request")

            limits = self._limits(item, intent, profile, because)
            if limits:
                parts["limits"] = sum(limits) / len(limits)
            if intent.wants_cheap and item.price is not None and item.currency == "INR":
                parts["limits"] = parts.get("limits", 0) + 1 / (1 + float(item.price) / 3000)

            # Newest first, so the latest like has the strongest pull.
            similar = [
                ((0.6 * (item.city.id == r.city.id) + 0.4 * (item.category == r.category)) * 0.8**age, r)
                for age, r in enumerate(recent)
            ]
            if similar and (best := max(similar, key=lambda s: s[0]))[0] > 0:
                parts["recent"] = best[0]
                because("personal", f"Because you liked {best[1].name} in {best[1].city.name}")
            if personal:
                parts["personal"] = personal[item.id]
                if "recent" in parts:
                    pass  # already explained by the like itself
                elif not intent.city and item.city.id in cities:
                    because("personal", f"You have shown interest in {item.city.name}")
                elif not intent.city and home and item.city.id == home.id:
                    because("personal", f"In {home.name}, your home city")
                elif not intent.city and home and item.city.region == home.region:
                    because("personal", f"In {home.region}, close to home")
                elif not intent.city and personal[item.id] >= 0.8:
                    because("personal", "Suggested by travel patterns similar to yours")
            if match := sorted(item.kinds & profile.interests, key=lambda m: ("_" in m, m)):
                parts["interest"] = 1
                because("personal", f"Fits your interest in {match[0].replace('_', ' ')}")
            if region_key(item.city.region) in profile.regions:
                parts["region"] = 1
                if not intent.city:
                    because("personal", f"In {item.city.region}, one of your preferred regions")

            if intent.text:
                for name in TASTE & parts.keys():
                    parts[name] *= 0.1  # a search follows the request first, then taste
            score = sum(WEIGHTS[name] * value for name, value in parts.items())
            if item.id in dismissed:
                score -= 10
            elif item.id in kept and not intent.text:
                score -= 5  # when browsing, make room for places they have not picked yet
            if not reasons:
                because("quality", "Well rated in the travel catalogue")
            scored.append(Scored(item, score, reasons[:4]))
        return sorted(scored, key=lambda s: (-s.score, s.item.id))

    def _personal(self, pool: list[Item], profile: Profile) -> dict[str, float]:
        """The trained model's score for each candidate, stretched to 0..1."""
        if not self.model or not pool or not (profile.history or profile.home_city or profile.regions):
            return {}
        space = self.model.space
        traveller = space.traveller(profile.history, profile.home_city, profile.regions, profile.interests)
        scores = self.model.scores(traveller)[[space.position[i.id] for i in pool]]
        low, high = float(np.min(scores)), float(np.max(scores))
        return {i.id: (float(s) - low) / (high - low) for i, s in zip(pool, scores)} if high > low else {}

    @staticmethod
    def _limits(item: Item, intent: Intent, profile: Profile, because) -> list[float]:
        """One 0/1 entry for each limit that this item can actually be checked against."""
        checks = []
        cap = intent.price_max or profile.budget_max
        # The dataset has no exchange rates, so a rupee limit says nothing about other currencies.
        if cap and item.price is not None and item.currency == "INR":
            ok = item.price <= cap
            checks.append(float(ok))
            because("budget", f"{'Within' if ok else 'Above'} your ₹{cap:,.0f} budget")
        if intent.stars_min and item.stars is not None:
            checks.append(float(item.stars >= intent.stars_min))
            if checks[-1]:
                because("quality", f"{item.stars}-star property")
        if intent.duration_max and item.duration_minutes is not None:
            checks.append(float(item.duration_minutes <= intent.duration_max))
            if checks[-1]:
                because("duration", f"Takes about {item.duration_minutes} minutes")
        return checks

    @staticmethod
    def _spread(ranked: list[Scored], k: int, mix_categories: bool) -> list[Scored]:
        cities, kinds, chosen, later = Counter(), Counter(), [], []
        for entry in ranked:
            city, kind = entry.item.city.id, entry.item.category
            if cities[city] < 3 and (kinds[kind] < 4 or not mix_categories):
                cities[city] += 1
                kinds[kind] += 1
                chosen.append(entry)
                if len(chosen) == k:
                    return chosen
            else:
                later.append(entry)
        return (chosen + later)[:k]


def to_payload(entry: Scored, position: int) -> dict[str, Any]:
    item = entry.item
    return {
        "id": item.id,
        "entity_type": item.type,
        "name": item.name,
        "city": item.city.name,
        "region": item.city.region,
        "category": item.category,
        "rating": item.rating,
        # Money stays a two-place decimal string plus its currency, never a float.
        "cost": str(item.price) if item.price is not None else None,
        "currency": item.currency,
        "description": item.description,
        "latitude": item.lat,
        "longitude": item.lng,
        "tags": item.tags,
        "matchReasons": entry.reasons,
        "isTopPick": position == 0,
        "score": round(entry.score, 4),
    }
