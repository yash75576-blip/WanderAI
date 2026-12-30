"""Day-by-day trip planner. No outside services: the timetable is found by dynamic programming.

1. The recommender scores every activity in the city for this traveller.
2. For each day, `day_routes` finds the earliest possible finish for every set of activities that fits
   between opening and closing times, closed days, visit lengths, travel and lunch (Held-Karp, layer by layer).
3. `Days` joins the days, so no activity repeats, and picks the best total within the budget.

The result is optimal for the activities considered, under the travel estimate below.
"""
import math
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

import numpy as np

from app.recommender.catalog import Item, distance_km
from app.recommender.engine import DISMISSALS, KEPT, Profile, Recommender
from app.recommender.query import Intent, kinds_for

PACE = {"relaxed": (10 * 60, 17 * 60), "balanced": (9 * 60, 19 * 60), "packed": (8 * 60, 21 * 60)}
LUNCH_FROM, LUNCH_MINUTES = 12 * 60 + 30, 60
CONSIDERED = 15  # the best-matching activities the optimiser chooses from: every one the dataset has per city
MAX_DAYS = 5
THEME_BONUS = 0.8  # an activity of a kind they asked for is worth about two others
LATE = 10**6  # stands for "impossible"
TRAVEL_PENALTY = 0.001  # per minute: breaks ties towards less travelling


class PlanError(ValueError):
    """The request cannot be planned. The message is shown to the traveller."""


@dataclass
class DayRule:
    """What one day must hold when a traveller changes part of a plan. Every rule left empty allows anything."""

    only: frozenset[str] | None = None  # exactly these activities
    keep: frozenset[str] = frozenset()
    nearly: frozenset[str] = frozenset()  # all of these but one, at most
    without: frozenset[str] = frozenset()
    one_of: frozenset[str] = frozenset()  # at least one of these
    max_cost: Decimal | None = None  # for the whole group
    max_stops: int | None = None

    def allows(self, bits: np.ndarray, items: list[Item], cost: np.ndarray) -> np.ndarray:
        """`bits` has a row per set of activities and a column per activity."""
        inside = lambda ids: np.array([i.id in ids for i in items])
        ok = np.ones(len(bits), dtype=bool)
        if self.only is not None:
            ok &= (bits == inside(self.only)).all(1)
        if self.keep:
            ok &= bits[:, inside(self.keep)].all(1)
        if self.nearly:
            ok &= bits[:, inside(self.nearly)].sum(1) >= len(self.nearly) - 1
        if self.without:
            ok &= ~bits[:, inside(self.without)].any(1)
        if self.one_of:
            ok &= bits[:, inside(self.one_of)].any(1)
        if self.max_cost is not None:
            ok &= bits @ cost <= coins(self.max_cost)
        if self.max_stops is not None:
            ok &= bits.sum(1) <= self.max_stops
        return ok


@dataclass
class Changes:
    """The parts of an existing plan to hold on to or alter."""

    rules: list[DayRule] = field(default_factory=list)  # one per day
    hotel: str | None = None  # stay here
    max_night: Decimal | None = None  # a stay cheaper than this, per room and night
    stars: tuple[int, int] | None = None  # fewest and most
    not_hotel: str | None = None


@dataclass
class Routes:
    travel: np.ndarray  # minutes of travel for each set of activities, LATE when the set does not fit
    finish: np.ndarray  # earliest finish for each set and last activity
    parent: np.ndarray


def travel_minutes(a, b) -> int:
    """An estimate: straight line plus 30% for roads, at 20 km/h, plus 5 minutes to set off."""
    return math.ceil(distance_km(a, b) * 1.3 / 20 * 60) + 5


def after_lunch(time):
    """Lunch starts as soon as an activity ends at or after 12:30."""
    return time + np.where(time >= LUNCH_FROM, LUNCH_MINUTES, 0)


def day_routes(items: list[Item], base, weekday: int, hours: str | tuple[int, int]) -> Routes:
    """`hours` is a pace, or the first and last minute of the day."""
    n, (start, end) = len(items), PACE.get(hours, hours)
    legs = np.array([[travel_minutes(a, b) for b in items] for a in items]).reshape(n, n)
    to_base = np.array([travel_minutes(base, i) for i in items])
    opens = np.array([i.opens or 0 for i in items])
    closes = np.array([24 * 60 if i.closes is None else i.closes for i in items])
    lasts = np.array([i.duration_minutes for i in items])
    allowed = np.array([weekday not in i.closed_days for i in items])

    finish = np.full((1 << n, n), LATE)
    travel = np.full((1 << n, n), LATE)
    parent = np.full((1 << n, n), -1)

    def visit(j, leave):
        """Finish times when setting off at `leave` (already including the leg) for activity j."""
        done = np.maximum(leave, opens[j]) + lasts[j]
        return np.where(allowed[j] & (done <= closes[j]) & (done + to_base[j] <= end), done, LATE)

    for j in range(n):
        finish[1 << j, j] = visit(j, np.array(start + to_base[j]))
        if finish[1 << j, j] < LATE:
            travel[1 << j, j] = to_base[j]
    masks = np.array([1 << j for j in range(n) if finish[1 << j, j] < LATE], dtype=int)
    while len(masks):
        found = []
        for j in range(n):
            before = masks[masks & (1 << j) == 0]
            if not len(before):
                continue
            leave = np.where(finish[before] < LATE, after_lunch(finish[before]) + legs[:, j], LATE)
            done = visit(j, leave)
            best = done.argmin(1)
            rows = np.arange(len(before))
            ok = done[rows, best] < LATE
            after, best, rows = before[ok] | 1 << j, best[ok], rows[ok]
            finish[after, j] = done[rows, best]
            travel[after, j] = travel[before[ok], best] + legs[best, j]
            parent[after, j] = best
            found.append(after)
        masks = np.unique(np.concatenate(found)) if found else np.array([], dtype=int)

    total = np.where(finish < LATE, travel + to_base, LATE).min(1) if n else np.array([LATE])
    total[0] = 0  # a free day always fits
    return Routes(total, finish, parent)


def fairest(worth: np.ndarray, possible: np.ndarray) -> np.ndarray:
    """Scores every set of activities for a group. `worth` has a row per set and a column per traveller.

    A traveller's share is what a set is worth to them, against the best possible trip made only for them.
    The set with the highest lowest share wins. Within one percentage point, the average share decides.
    """
    share = worth / np.maximum(worth[possible].max(0), 1e-9)
    return np.floor(share.min(1) * 100 + 1e-9) + share.mean(1)


class Days:
    """Every set of activities the days can hold between them, within the budget.

    `cost` and `budget` are whole numbers of the smallest coin. This is the slow part and does not depend
    on taste, so a group shares it.
    """

    def __init__(self, days: list[Routes], cost: np.ndarray, budget: int | None) -> None:
        size = len(days[0].travel)
        masks = np.arange(size)
        self.bits = masks[:, None] >> np.arange(len(cost)) & 1
        affordable = self.bits @ cost <= budget if budget is not None else np.ones(size, dtype=bool)

        self.minutes = np.full(size, LATE)  # least travel for each set
        self.minutes[0] = 0
        self.chosen = []
        for day in days:
            joined, pick = np.full(size, LATE), np.zeros(size, dtype=int)
            reached = masks[self.minutes < LATE]
            for today in masks[(day.travel < LATE) & affordable]:
                free = reached[reached & today == 0]
                union, minutes = free | today, self.minutes[free] + day.travel[today]
                better = minutes < joined[union]
                joined[union[better]], pick[union[better]] = minutes[better], today
            self.minutes = joined
            self.chosen.append(pick)
        self.possible = (self.minutes < LATE) & affordable

    def best(self, value: np.ndarray) -> list[int]:
        """The best set for each day. `value` has one entry per activity, or a row per traveller for a group."""
        worth, travel = self.bits @ value.T, TRAVEL_PENALTY * self.minutes
        if value.ndim == 2:
            worth, travel = fairest(worth, self.possible), travel / len(self.bits[0])  # shares are smaller numbers
        mask, plan = int(np.where(self.possible, worth - travel, -np.inf).argmax()), []
        for pick in reversed(self.chosen):
            plan.append(int(pick[mask]))
            mask ^= plan[-1]
        return plan[::-1]


def order(routes: Routes, items: list[Item], base, mask: int) -> list[int]:
    if not mask:
        return []
    home = np.array([travel_minutes(base, i) for i in items])
    last, route = int((routes.finish[mask] + home).argmin()), []
    while last >= 0:
        route.append(last)
        previous = int(routes.parent[mask, last])
        mask, last = mask ^ 1 << last, previous
    return route[::-1]


def timetable(route: list[Item], base, hours: str | tuple[int, int]) -> tuple[list[dict], int]:
    """Clock times for a route, with the same rules as `day_routes`."""
    time, place, stops = PACE.get(hours, hours)[0], base, []
    for item in route:
        lunch = bool(stops) and time >= LUNCH_FROM
        travel = travel_minutes(place, item)
        begin = max(time + LUNCH_MINUTES * lunch + travel, item.opens or 0)
        stops.append({"item": item, "start": begin, "end": begin + item.duration_minutes, "travel": travel, "lunch_before": lunch})
        time, place = stops[-1]["end"], item
    return stops, (time + travel_minutes(place, base) if route else time)


def coins(amount: Decimal) -> int:
    return int((amount * 100).to_integral_value())


def make_plan(
    engine: Recommender, profile: Profile, city_id: str, start: date, days: int, pace: str = "balanced",
    travellers: int = 1, budget: Decimal | None = None, exclude: frozenset[str] = frozenset(),
    themes: frozenset[str] = frozenset(), avoid: frozenset[str] = frozenset(),
    companions: Sequence[frozenset[str]] = (), fair: bool = True,
    hours: dict[int, tuple[int, int]] | None = None, changes: Changes | None = None,
) -> dict:
    """`companions` are the interests of each other person the plan should suit. `themes` and `avoid` are concepts from query.WORDS. Avoided kinds of activity are never planned.
    `hours` gives some days, counted from 0, their own first and last minute."""
    catalog = engine.catalog
    city = catalog.cities.get(city_id)
    if city is None:
        raise PlanError("Choose a city from the list.")
    # The trip has its own budget, in the city's currency.
    profile = Profile(profile.interests, profile.regions, None, profile.home_city, profile.history)
    kept, dismissed = set(), set()
    for event, item_id in profile.history:
        if event in KEPT:
            kept.add(item_id)
            dismissed.discard(item_id)
        elif event in DISMISSALS:
            dismissed.add(item_id)
            kept.discard(item_id)

    local = [i for i in catalog.items.values() if i.city.id == city_id and i.id not in exclude]
    intent = Intent(city=city, wants_cheap="budget" in themes)
    offered = {c for c in themes - {"budget"} if any(i.kinds & kinds_for(c) for i in local)}
    intent.concepts = offered
    left = None if budget is None else coins(budget)
    nights, rooms = days - 1, math.ceil(travellers / 2)
    hotel = None
    if nights:
        hotels = [s for s in engine.rank([i for i in local if i.type == "hotel" and i.price is not None], intent, profile)]
        if changes:
            hotels = [
                s for s in hotels
                if (changes.hotel is None or s.item.id == changes.hotel) and s.item.id != changes.not_hotel
                and (changes.max_night is None or s.item.price < changes.max_night)
                and (changes.stars is None or changes.stars[0] <= (s.item.stars or 0) <= changes.stars[1])
            ]
            if not hotels:
                raise PlanError("No other place to stay fits that.")
        price = {s.item.id: coins(s.item.price) * nights * rooms for s in hotels}
        # Leave at least 30% of the budget for the trip itself, unless only the cheapest stay fits.
        hotel = next((s for s in hotels if left is None or price[s.item.id] <= left * 7 // 10), None)
        if hotel is None:
            hotel = min(hotels, key=lambda s: price[s.item.id], default=None)
            if hotel is None:
                raise PlanError(f"No places to stay are listed for {city.name}.")
            if price[hotel.item.id] > left:
                needed = Decimal(price[hotel.item.id]) / 100
                raise PlanError(f"The cheapest stay for this trip costs {needed:,.0f} {hotel.item.currency}. Raise the budget or shorten the trip.")
        if left is not None:
            left -= price[hotel.item.id]
    base = hotel.item if hotel else city

    pool = [
        i for i in local
        if i.type == "poi" and (i.id in kept or i.id not in dismissed) and not any(i.kinds & kinds_for(c) for c in avoid)
    ]
    ranked = engine.rank(pool, intent, Profile(profile.interests, profile.regions, None, profile.home_city,
                                              [h for h in profile.history if h[1] not in kept | dismissed]))
    ranked.sort(key=lambda s: s.item.id not in kept)  # places they liked or saved come first
    if changes:  # what the plan already holds must stay available
        held = {i for r in changes.rules for i in (r.only or frozenset()) | r.keep}
        ranked.sort(key=lambda s: s.item.id not in held)
    ranked = ranked[:CONSIDERED]
    items = [s.item for s in ranked]
    if not items:
        raise PlanError(f"No activities are left to plan in {city.name}.")
    low, high = min(s.score for s in ranked), max(s.score for s in ranked)
    own = np.array([
        (1.5 if s.item.id in kept else 0.4 + 0.6 * ((s.score - low) / (high - low) if high > low else 1))
        + THEME_BONUS * any(s.item.kinds & kinds_for(c) for c in offered)
        for s in ranked
    ])
    group = [own + [THEME_BONUS * bool(i.kinds & profile.interests) for i in items]]
    for interests in companions:
        scores = {s.item.id: s.score for s in engine.rank(items, intent, Profile(set(interests)))}
        low, high = min(scores.values()), max(scores.values())
        group.append(np.array([
            0.4 + 0.6 * ((scores[i.id] - low) / (high - low) if high > low else 1)
            + THEME_BONUS * bool(i.kinds & interests) + THEME_BONUS * any(i.kinds & kinds_for(c) for c in offered)
            for i in items
        ]))
    value = (np.array(group) if fair else np.mean(group, 0)) if companions else own
    cost = np.array([coins(i.price or Decimal(0)) * travellers for i in items], dtype=np.int64)

    dates = [start + timedelta(days=n) for n in range(days)]
    windows = [(hours or {}).get(n, PACE[pace]) for n in range(days)]
    kinds_of_day = [(d.weekday(), w) for d, w in zip(dates, windows)]
    found = {k: day_routes(items, base, *k) for k in set(kinds_of_day)}
    routes = [found[k] for k in kinds_of_day]
    if changes and changes.rules:
        bits = np.arange(1 << len(items))[:, None] >> np.arange(len(items)) & 1
        routes = [
            Routes(np.where(rule.allows(bits, items, cost), r.travel, LATE), r.finish, r.parent) for r, rule in zip(routes, changes.rules)
        ]
    trip = Days(routes, cost, left)
    if not trip.possible.any():
        raise PlanError("Nothing fits those limits.")
    chosen = trip.best(value)
    shares = []
    # A share compares with the best trip for one person alone, which owes nothing to an earlier plan.
    ideal = Days([found[k] for k in kinds_of_day], cost, left) if companions and changes else trip
    for worth in group if companions else []:
        alone = ideal.best(worth)
        total = lambda masks: sum(w for mask in masks for n, w in enumerate(worth) if mask >> n & 1)
        shares.append(total(chosen) / (total(alone) or 1))

    planned = []
    for day, route, mask, window in zip(dates, routes, chosen, windows):
        stops, back = timetable([items[n] for n in order(route, items, base, mask)], base, window)
        planned.append({"date": day, "stops": stops, "back": back})
    reasons = {s.item.id: [r for r in s.reasons if r["type"] != "location"] for s in ranked}
    for item_id in kept & reasons.keys():
        reasons[item_id] = [{"type": "personal", "text": "You liked or saved this place"}]
    used = [stop["item"] for day in planned for stop in day["stops"]]
    activities = sum((i.price or Decimal(0)) for i in used) * travellers
    stay = hotel.item.price * nights * rooms if hotel else Decimal(0)
    return {
        "city": city, "currency": catalog.currencies[city_id], "hotel": hotel, "nights": nights, "rooms": rooms,
        "days": planned, "reasons": reasons, "shares": shares, "own_interests": profile.interests, "stay_cost": stay, "activity_cost": activities, "total": stay + activities,
    }
