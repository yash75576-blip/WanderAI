"""Day-by-day trip planner. No outside services: the timetable is found by dynamic programming.

1. The recommender scores every activity in the city for this traveller.
2. For each day, `day_routes` finds the earliest possible finish for every set of activities that fits
   between opening and closing times, closed days, visit lengths, travel and lunch (Held-Karp, layer by layer).
3. `combine` joins the days, so no activity repeats, and picks the best total within the budget.

The result is optimal for the activities considered, under the travel estimate below.
"""
import math
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

import numpy as np

from app.recommender.catalog import Item, distance_km
from app.recommender.engine import DISMISSALS, KEPT, Profile, Recommender
from app.recommender.query import Intent

PACE = {"relaxed": (10 * 60, 17 * 60), "balanced": (9 * 60, 19 * 60), "packed": (8 * 60, 21 * 60)}
LUNCH_FROM, LUNCH_MINUTES = 12 * 60 + 30, 60
CONSIDERED = 15  # the best-matching activities the optimiser chooses from: every one the dataset has per city
MAX_DAYS = 5
LATE = 10**6  # stands for "impossible"
TRAVEL_PENALTY = 0.001  # per minute: breaks ties towards less travelling


class PlanError(ValueError):
    """The request cannot be planned. The message is shown to the traveller."""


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


def day_routes(items: list[Item], base, weekday: int, pace: str) -> Routes:
    n, (start, end) = len(items), PACE[pace]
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


def combine(days: list[Routes], value: np.ndarray, cost: np.ndarray, budget: int | None) -> list[int]:
    """The best set of activities for each day. `cost` and `budget` are whole numbers of the smallest coin."""
    size = len(days[0].travel)
    masks = np.arange(size)
    bits = masks[:, None] >> np.arange(len(value)) & 1
    worth, spent = bits @ value, bits @ cost
    affordable = spent <= budget if budget is not None else np.ones(size, dtype=bool)

    best = np.full(size, LATE)
    best[0] = 0
    chosen = []
    for day in days:
        joined, pick = np.full(size, LATE), np.zeros(size, dtype=int)
        reached = masks[best < LATE]
        for today in masks[(day.travel < LATE) & affordable]:
            free = reached[reached & today == 0]
            union, minutes = free | today, best[free] + day.travel[today]
            better = minutes < joined[union]
            joined[union[better]], pick[union[better]] = minutes[better], today
        best = joined
        chosen.append(pick)
    score = np.where((best < LATE) & affordable, worth - TRAVEL_PENALTY * best, -np.inf)
    mask, plan = int(score.argmax()), []
    for pick in reversed(chosen):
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


def timetable(route: list[Item], base, pace: str) -> tuple[list[dict], int]:
    """Clock times for a route, with the same rules as `day_routes`."""
    time, place, stops = PACE[pace][0], base, []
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
) -> dict:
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
    intent = Intent(city=city)
    left = None if budget is None else coins(budget)
    nights, rooms = days - 1, math.ceil(travellers / 2)
    hotel = None
    if nights:
        hotels = [s for s in engine.rank([i for i in local if i.type == "hotel" and i.price is not None], intent, profile)]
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

    pool = [i for i in local if i.type == "poi" and (i.id in kept or i.id not in dismissed)]
    ranked = engine.rank(pool, intent, Profile(profile.interests, profile.regions, None, profile.home_city,
                                              [h for h in profile.history if h[1] not in kept | dismissed]))
    ranked.sort(key=lambda s: s.item.id not in kept)  # places they liked or saved come first
    ranked = ranked[:CONSIDERED]
    items = [s.item for s in ranked]
    if not items:
        raise PlanError(f"No activities are left to plan in {city.name}.")
    low, high = min(s.score for s in ranked), max(s.score for s in ranked)
    value = np.array([
        1.5 if s.item.id in kept else 0.4 + 0.6 * ((s.score - low) / (high - low) if high > low else 1) for s in ranked
    ])
    cost = np.array([coins(i.price or Decimal(0)) * travellers for i in items], dtype=np.int64)

    dates = [start + timedelta(days=n) for n in range(days)]
    weekly = {w: day_routes(items, base, w, pace) for w in {d.weekday() for d in dates}}
    routes = [weekly[d.weekday()] for d in dates]
    chosen = combine(routes, value, cost, left)

    planned = []
    for day, route, mask in zip(dates, routes, chosen):
        stops, back = timetable([items[n] for n in order(route, items, base, mask)], base, pace)
        planned.append({"date": day, "stops": stops, "back": back})
    reasons = {s.item.id: [r for r in s.reasons if r["type"] != "location"] for s in ranked}
    for item_id in kept & reasons.keys():
        reasons[item_id] = [{"type": "personal", "text": "You liked or saved this place"}]
    used = [stop["item"] for day in planned for stop in day["stops"]]
    activities = sum((i.price or Decimal(0)) for i in used) * travellers
    stay = hotel.item.price * nights * rooms if hotel else Decimal(0)
    return {
        "city": city, "currency": catalog.currencies[city_id], "hotel": hotel, "nights": nights, "rooms": rooms,
        "days": planned, "reasons": reasons, "stay_cost": stay, "activity_cost": activities, "total": stay + activities,
    }
