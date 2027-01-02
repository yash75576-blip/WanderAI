"""Changes a finished plan from one typed request: "make day 2 cheaper", "swap the museum for something outdoors".

Plain rules, no outside service. `read_edit` turns the request into attempts, best first. Each attempt says what
every day must hold, and the planner then finds the best plan that obeys it. The first attempt that works is used,
so days that were not mentioned stay as they are whenever that is possible.
"""
import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from typing import Any

from app.planner import MAX_DAYS, PACE, Changes, DayRule, PlanError
from app.recommender.catalog import Catalog, Item
from app.recommender.query import TYPES, kinds_for
from app.trip_text import (
    DAY, MAX_TRAVELLERS, NUM, WEEKDAYS, Reader, Trip, normalise, read_budget, read_dates, read_days, read_themes,
    read_travellers, value, whole, words,
)

EXAMPLES = "Try “make day 2 cheaper”, “swap the museum for something outdoors” or “start later on day 1”."


@dataclass
class State:
    """The plan on screen."""

    trip: dict[str, Any]  # the fields of a plan request
    days: list[list[Item]]
    hotel: Item | None

    @property
    def travellers(self) -> int:
        return self.trip["travellers"]

    def cost(self, day: int) -> Decimal:
        return sum((i.price or Decimal(0) for i in self.days[day]), Decimal(0)) * self.travellers


@dataclass
class Attempt:
    trip: dict[str, Any]
    changes: Changes
    note: str = ""


ORDINALS = {
    1: "first|1st|pehla|pehle|pahla|पहला|पहले", 2: "second|2nd|doosra|doosre|dusra|dusre|दूसरा|दूसरे", 3: "third|3rd|teesra|teesre|tisra|तीसरा|तीसरे",
    4: "fourth|4th|chautha|chauthe|चौथा|चौथे", 5: "fifth|5th|panchva|पांचवा|पांचवे",
}
SWAP = words("swap|replace|change|switch|exchange|badlo|badal do|badal|बदलो|बदल दो|बदल")
REMOVE = words("remove|drop|skip|mat rakho|delete|cancel|take out|get rid of|without|no|avoid|dont like|do not like|don t like|dont want|do not want|don t want|leave out|free of|hatao|hata do|nikalo|nikal do|हटाओ|हटा दो|हटा|निकालो")
ADD = words("add|include|fit in|squeeze in|put in|visit|go to|i want|we want|want|more|another|extra|jodo|jod do|जोड़ो|जोड़ दो|जोड़")
MOVE = words("move|shift|put|do")
CHEAPER = words("cheaper|cheap|less expensive|lower cost|less money|lower the cost|lower the price|cut the cost|save money|reduce the cost|affordable|too expensive|expensive|too costly|costly|pricey|sasta|saste|sasti|सस्ता|सस्ते|सस्ती")
FREE = words("free|empty|clear|off|khali|खाली")
STAY = words("hotel|hotels|stay|accommodation|room|होटल")
RELAX = words("relaxed|relaxing|relax|slower|slow|easier|easy|less packed|less busy|less hectic|lighter|rest|less tiring|fewer things|fewer activities|aaram|aaram se|आराम|आराम से")
PACK = words("busier|fuller|more packed|packed|more activities|more things|see more|fill")
VERB = rf"(?:{SWAP}|{REMOVE}|{ADD}|{MOVE}|{words('make|start|begin|finish|end|find|keep|give|set')})"
WANTS: list[tuple[str, str, Callable[[Item], bool]]] = [
    (words("outdoors|outdoor|outside|open air|in the open|bahar|बाहर"), "outdoors", lambda i: "outdoor" in i.kinds and "museum" not in i.kinds),
    (words("indoors|indoor|inside|under a roof"), "indoors", lambda i: "indoor" in i.kinds),
    (words("free|no entry fee|costs nothing"), "free", lambda i: not i.price),
]


def names(items) -> str:
    listed = [i.name for i in items]
    return " and ".join(filter(None, [", ".join(listed[:-1]), *listed[-1:]]))


def split(text: str) -> list[str]:
    """Separate requests: "make day 2 cheaper and add a beach" is two."""
    parts = re.split(rf"\s;\s(?=(?:please\s)?{VERB}(?!\S))|\s(?:and then|then|and|aur|और)\s(?=(?:also\s)?{VERB}(?!\S))", f" {normalise(text)} ")
    found: list[str] = []
    for part in filter(None, (p.strip(" ;") for p in parts)):
        # "The first day is too expensive, make it cheaper" is one request: its first half asks for nothing.
        if found and not re.match(rf"(?:\S+ ){{0,3}}?{VERB}(?!\S)", found[-1]):
            found[-1] += f" ; {part}"
        else:
            found.append(part)
    return found


class Edit:
    def __init__(self, catalog: Catalog, text: str, state: State, today: date) -> None:
        self.catalog, self.state, self.today = catalog, state, today
        self.r = Reader(text)
        self.used = {i.id for day in state.days for i in day}
        self.local = [i for i in catalog.items.values() if i.type == "poi" and i.city.id == state.trip["city_id"]]

    # ── What the request talks about ───────────────────────────────────────

    def take_days(self) -> list[int]:
        """The days named, counted from 0. They are removed from the text."""
        count, found = len(self.state.days), []
        numbered = rf"(?:{DAY}) (?P<n>{NUM})(?: (?:{words('and|or|to|aur|और')}) (?:(?:{DAY}) )?(?P<m>{NUM}))?"
        while m := self.r.take(numbered):
            found += [int(value(n)) - 1 for n in (m["n"], m["m"]) if n]
        for number, listed in ORDINALS.items():
            if self.r.take(rf"(?:the )?(?:{words(listed)}) (?:{DAY})"):
                found.append(number - 1)
        if self.r.take(rf"(?:the )?(?:{words('last|final|aakhri|akhri|आखिरी')}) (?:{DAY})"):
            found.append(count - 1)
        start = self.state.trip["start_date"].weekday()
        for number, listed in enumerate(WEEKDAYS):
            if (number - start) % 7 < count and self.r.take(rf"(?:on )?(?:{words(listed)})"):
                found.append((number - start) % 7)
        for day in found:
            if not 0 <= day < count:
                raise PlanError(f"This trip has {count} {'day' if count == 1 else 'days'}, so there is no day {day + 1}.")
        return list(dict.fromkeys(found))

    def wish(self, text: str) -> tuple[str, Callable[[Item], bool]] | None:
        """The kind of place, or the one place, that the words ask for."""
        for pattern, label, test in WANTS:
            if whole(pattern).search(text):
                return label, test
        if named := self.named(text, self.local):
            ids = {i.id for i in named}
            return named[0].name, lambda i: i.id in ids
        themes, _ = read_themes(text)
        concepts = [t for t in themes if t not in TYPES and t != "budget" and any(i.kinds & kinds_for(t) for i in self.local)]
        if concepts:
            return " and ".join(c.replace("_", " ") for c in concepts), lambda i: any(i.kinds & kinds_for(c) for c in concepts)
        return None

    def named(self, text: str, items: list[Item]) -> list[Item]:
        """Places whose whole name, or all of it but the city, appears in the words."""
        city = normalise(self.catalog.cities[self.state.trip["city_id"]].name)
        found = []
        for i in items:
            full = normalise(i.name)
            short = " ".join(w for w in full.split() if w not in city.split())
            if whole(re.escape(full)).search(text) or (len(short.split()) > 1 and whole(re.escape(short)).search(text)):
                found.append(i)
        return found

    def target(self, text: str, days: list[int]) -> list[tuple[int, Item]]:
        """The stops of the plan that the words describe, with their days."""
        stops = [(d, i) for d in days or range(len(self.state.days)) for i in self.state.days[d]]
        if len(days) == 1:
            here = self.state.days[days[0]]
            for number, listed in ORDINALS.items():
                if whole(rf"(?:{words(listed)}) (?:{words('stop|place|activity')})|(?:stop) {number}").search(text) and number <= len(here):
                    return [(days[0], here[number - 1])]
            if whole(words("last stop|last place|last activity")).search(text) and here:
                return [(days[0], here[-1])]
        exact = {i.id for i in self.named(text, [i for _, i in stops])}
        if exact:
            return [s for s in stops if s[1].id in exact]
        if wanted := self.wish(text):
            if matching := [s for s in stops if wanted[1](s[1])]:
                # "The museum" is a museum before it is a fort that happens to have a quiet corner.
                main = [s for s in matching if normalise(s[1].category) in wanted[0]]
                return main or matching
        plain = {w for w in text.split() if len(w) > 3}
        return [s for s in stops if plain & set(normalise(s[1].name).split())]

    # ── Building attempts ──────────────────────────────────────────────────

    def same(self, day: int) -> DayRule:
        return DayRule(only=frozenset(i.id for i in self.state.days[day]))

    def attempt(self, rules: dict[int, DayRule], note: str = "", keep_hotel: bool = True, others: str = "same", **trip) -> Attempt:
        """`others` is what happens to days without a rule: "same", "fewer" (nothing new) or "any"."""
        rest = {
            "same": self.same, "any": lambda d: DayRule(),
            "fewer": lambda d: DayRule(without=frozenset(i.id for i in self.local if i not in self.state.days[d])),
        }[others]
        days = [rules[d] if d in rules else rest(d) for d in range(len(self.state.days))]
        hotel = self.state.hotel.id if keep_hotel and self.state.hotel else None
        return Attempt({**self.state.trip, **trip}, Changes(days, hotel), note)

    def ids(self, day: int, *leave: Item) -> frozenset[str]:
        return frozenset(i.id for i in self.state.days[day] if i not in leave)

    def new(self, test: Callable[[Item], bool]) -> frozenset[str]:
        return frozenset(i.id for i in self.local if test(i) and i.id not in self.used and i.id not in self.state.trip["exclude"])

    def replace_stop(self, day: int, item: Item, wanted=None) -> list[Attempt]:
        label, test = wanted or ("", lambda i: True)
        options = self.new(test) - {item.id}
        if wanted and not options:
            raise PlanError(f"I found no other place in {item.city.name} that is {label}." if label in ("outdoors", "indoors", "free", "cheaper")
                            else f"I found no other place for “{label}” in {item.city.name}.")
        gone = frozenset({item.id})
        exclude = [*self.state.trip["exclude"], item.id][-50:]
        stops = len(self.state.days[day])
        tries = [self.attempt({day: DayRule(keep=self.ids(day, item), without=gone, one_of=options, max_stops=stops)}, exclude=exclude)] if options else []
        if wanted:
            tries.append(self.attempt({day: DayRule(nearly=self.ids(day, item), without=gone, one_of=options)}, "Another stop had to go to make room.", exclude=exclude))
            tries.append(self.attempt({day: DayRule(without=gone, one_of=options)}, f"The new stop did not fit beside the others, so more of day {day + 1} changed.", exclude=exclude))
        else:
            tries.append(self.attempt({day: DayRule(only=self.ids(day, item))}, f"Nothing else fits day {day + 1} in its place.", exclude=exclude))
        return tries

    def attempts(self) -> list[Attempt]:
        r, state = self.r, self.state
        count = len(state.days)

        # Two whole days changing places.
        if m := r.take(rf"(?:{SWAP}) (?:{DAY}) (?P<a>{NUM}) (?:{words('and|with|for|to')}) (?:(?:{DAY}) )?(?P<b>{NUM})"):
            a, b = (int(value(m[k])) - 1 for k in "ab")
            if not (0 <= a < count and 0 <= b < count and a != b):
                raise PlanError(f"Choose two different days from 1 to {count}.")
            hours = {({a: b, b: a}).get(d, d): h for d, h in state.trip["hours"].items()}
            other = lambda d: frozenset(i.id for i in self.local if i not in state.days[d])
            return [
                self.attempt({a: self.same(b), b: self.same(a)}, hours=hours),
                self.attempt({a: DayRule(without=other(b)), b: DayRule(without=other(a))}, "Some stops are closed or do not fit on the other day.", hours=hours),
            ]

        if found := self.length():
            return found
        if r.has(STAY):
            return self.stay()

        # "move the fort to day 3"
        if m := whole(rf"(?:{MOVE}) (?P<what>.+?) (?:{words('to|on|onto|into')})(?= (?:the )?(?:{DAY}|{'|'.join(words(o) for o in ORDINALS.values())}|{words('last')})(?!\S))").search(r.text):
            what = m["what"]
            days = self.take_days()
            matches = self.target(what, [])
            if days and matches:
                (source, item), goal = matches[0], days[-1]
                if source == goal:
                    raise PlanError(f"{item.name} is already on day {goal + 1}.")
                leave = {source: DayRule(only=self.ids(source, item))}
                add = self.ids(goal) | {item.id}
                other = frozenset(i.id for i in self.local if i.id not in add)
                return [
                    self.attempt({**leave, goal: DayRule(only=add)}),
                    self.attempt({**leave, goal: DayRule(keep=frozenset({item.id}), without=other)}, f"Day {goal + 1} could not hold everything, so something else had to go."),
                ]
            r.text = m["what"] + r.text[m.end():]

        if r.has(words("budget|people|persons|travellers|travelers|adults|date|dates|बजट|लोग")) or r.has("[₹$€£]"):
            before = r.text
            if found := self.details():
                return found
            r.text = before

        # "swap the museum for something outdoors"
        days = self.take_days()
        if m := whole(rf"(?:{SWAP}) (?P<old>.+?) (?:{words('for|with|by|to|into|se|से')}) (?P<new>.+)").search(r.text):
            matches = self.target(m["old"], days)
            if matches:
                day, item = matches[0]
                if whole(CHEAPER).search(m["new"]):
                    return self.cheaper_stop(day, item)
                wanted = self.wish(m["new"])
                if wanted is None and not whole(words("something|something else|anything|another|other|different|else")).search(m["new"]):
                    raise PlanError(f"I did not understand what to put in place of {item.name}. {EXAMPLES}")
                return self.replace_stop(day, item, wanted)
            if not days or m["old"].strip(" ;"):
                where = f"on day {days[0] + 1}" if len(days) == 1 else "in this plan"
                raise PlanError(f"I could not find “{m['old'].strip(' ;')}” {where}. Use the name on the card, such as {self.sample()}.")
            if wanted := self.wish(m["new"]):  # "change day 2 to something outdoors"
                return self.add(days, wanted)

        if found := self.clock(days):
            return found
        if r.has(words("entire day|whole day")) or (days and r.has(FREE) and not r.has(rf"(?:{REMOVE})|(?:{words('something|somewhere|activities|places')})")):
            if days:
                return [self.attempt({d: DayRule(only=frozenset()) for d in days})]

        if r.has(CHEAPER):
            matches = self.target(whole(CHEAPER).sub(" ", r.text), days) if not r.has(DAY) else []
            return self.cheaper_stop(*matches[0]) if matches and not self.only_days(r.text) else self.cheaper(days)
        if r.has(PACK) and not r.has(words("less packed|not packed")):
            return self.pace(days, "packed")
        if r.has(RELAX):
            return self.pace(days, "relaxed")

        if r.has(SWAP):
            if matches := self.target(whole(SWAP).sub(" ", r.text), days):
                return self.replace_stop(*matches[0])
            if days:  # "change day 2"
                gone = frozenset(i.id for d in days for i in state.days[d])
                return [self.attempt({d: DayRule(without=gone) for d in days})]
        if r.has(REMOVE):
            return self.remove(days)

        if found := self.details():
            return found
        if wanted := self.wish(r.text):
            return self.add(days, wanted)
        if missing := [t for t in read_themes(r.text)[0] if t not in TYPES and t != "budget"]:
            raise PlanError(f"No {missing[0].replace('_', ' ')} places are listed in {self.catalog.cities[state.trip['city_id']].name}.")
        raise PlanError(f"I did not understand that change. {EXAMPLES}")

    def sample(self) -> str:
        return next((f"“{i.name}”" for day in self.state.days for i in day), "“Jaipur Fort”")

    def only_days(self, text: str) -> bool:
        """True when nothing but filler is left, so the request is about whole days."""
        filler = words("make|it|the|a|an|this|that|on|please|trip|plan|whole|entire|for|to|be|is|of|do|karo|kar do|ko|को|करो|कर दो|me|us|much|bit|little|can|you")
        return not whole(filler).sub(" ", whole(filler).sub(" ", whole(CHEAPER).sub(" ", f"{text}"))).strip(" ;")

    def length(self) -> list[Attempt]:
        r, state, count = self.r, self.state, len(self.state.days)
        same = lambda order: [self.same(d) for d in order]
        fewer = lambda order: [DayRule(without=frozenset(i.id for i in self.local if i not in state.days[d])) for d in order]
        hotel = state.hotel.id if state.hotel else None

        def shorter(order: list[int]) -> list[Attempt]:
            if not order:
                raise PlanError("A plan needs at least one day.")
            hours = {n: state.trip["hours"][d] for n, d in enumerate(order) if d in state.trip["hours"]}
            trip = {**state.trip, "days": len(order), "hours": hours}
            return [Attempt(trip, Changes(same(order), hotel)), Attempt(trip, Changes(fewer(order), hotel), "Some stops do not fit on their new day.")]

        def longer(extra: int) -> list[Attempt]:
            if count + extra > MAX_DAYS:
                raise PlanError(f"A plan covers up to {MAX_DAYS} days.")
            trip = {**state.trip, "days": count + extra}
            return [Attempt(trip, Changes([*same(range(count)), *[DayRule()] * extra], hotel)), Attempt(trip, Changes(fewer(range(count)) + [DayRule()] * extra, None))]

        if m := r.take(rf"(?:{REMOVE}) (?:{DAY}) (?P<n>{NUM})"):
            gone = int(value(m["n"])) - 1
            if not 0 <= gone < count:
                raise PlanError(f"This trip has {count} {'day' if count == 1 else 'days'}, so there is no day {gone + 1}.")
            return shorter([d for d in range(count) if d != gone])
        if r.take(rf"(?:{REMOVE}) (?:the )?(?:last|final) (?:{DAY})") or r.take(rf"(?:one|a|1) (?:{DAY}) (?:less|shorter|fewer)|(?:{REMOVE}) (?:a|one|1) (?:{DAY})|one less (?:{DAY})"):
            return shorter(list(range(count - 1)))
        if m := r.take(rf"(?:add |stay |plus )?(?P<n>{NUM}|a|an|another|one more|an extra|extra) (?:more |extra |another )?(?:{DAY}) (?:more|longer|extra)") or r.take(
            rf"(?:add|stay|plus) (?:for )?(?P<n>{NUM}|an extra|an|another|a|one more|extra) (?:more |extra )?(?:{DAY})") or r.take(rf"(?P<n>one more|an extra|another|extra) (?:{DAY})"):
            return longer(int(value(m["n"])) if whole(NUM).fullmatch(m["n"]) else 1)
        if r.take(rf"(?:{DAY}|trip|it|plan) shorter|shorter trip|shorten (?:the |my )?(?:trip|plan|it)"):
            return shorter(list(range(count - 1)))
        if r.take(rf"(?:trip|it|plan) longer|longer trip|extend (?:the |my )?(?:trip|plan|it)"):
            return longer(1)
        if r.has(rf"(?:{words('make it|for|into|to')}) (?:a )?(?:{NUM}) (?:{DAY})") and (wanted := read_days(r)):
            if wanted == count:
                raise PlanError(f"The trip already has {count} {'day' if count == 1 else 'days'}.")
            return longer(wanted - count) if wanted > count else shorter(list(range(wanted)))
        return []

    def stay(self) -> list[Attempt]:
        r, hotel = self.r, self.state.hotel
        if hotel is None:
            raise PlanError("A one-day trip has no place to stay. Add a day first.")
        limits: dict[str, Any] = {"not_hotel": hotel.id}
        if m := r.take(rf"(?P<n>[1-5]|{'|'.join(k for k in ('one', 'two', 'three', 'four', 'five'))}) (?:star|stars)"):
            limits = {"stars": (int(value(m["n"])),) * 2}
            if limits["stars"][0] == hotel.stars:
                raise PlanError(f"{hotel.name} already has {hotel.stars} stars.")
        elif r.has(CHEAPER):
            limits = {"max_night": hotel.price}
        elif r.has(words("better|nicer|luxury|luxurious|fancier|posh|upgrade|accha|achha|अच्छा")):
            if (hotel.stars or 0) >= 5:
                raise PlanError("You already have a five-star stay.")
            limits = {"stars": ((hotel.stars or 0) + 1, 5)}
        tries = [self.attempt({}, keep_hotel=False), self.attempt({}, "Some stops are too far from the new place to stay.", keep_hotel=False, others="fewer")]
        for t in tries:
            t.changes = replace(t.changes, **limits)
        return tries

    def clock(self, days: list[int]) -> list[Attempt]:
        """Start and finish times, and free mornings, afternoons or evenings."""
        r, trip = self.r, self.state.trip
        at = rf"(?:{words('at|by|from|around|after|before')}) (?P<h>\d\d?)(?: (?:; )?(?P<min>[0-5]\d))?(?: (?P<ap>am|pm|a m|p m))?"
        begin, end = words("start|begin|leave|set off"), words("finish|end|be back|back|return|done|stop")
        start_at = end_at = later = earlier = None
        for pattern, is_start in ((rf"(?:{begin}) (?:\S+ ){{0,3}}?{at}", True), (rf"(?:{end}) (?:\S+ ){{0,3}}?{at}", False)):
            if m := r.take(pattern):
                hour, minute = int(m["h"]), int(m["min"] or 0)
                if hour > 23:
                    raise PlanError("I did not understand that time. Try “start day 2 at 10 am”.")
                if m["ap"]:
                    hour = hour % 12 + 12 * m["ap"].startswith("p")
                elif hour < (6 if is_start else 12):
                    hour += 12
                if is_start:
                    start_at = hour * 60 + minute
                else:
                    end_at = hour * 60 + minute
        if r.take(rf"(?:{begin}) (?:\S+ ){{0,3}}?(?:later|late)|(?:later|late) start|sleep in|lie in"):
            later = 60
        if r.take(rf"(?:{end}) (?:\S+ ){{0,3}}?(?:earlier|early)|(?:earlier|early) (?:finish|end|night)"):
            earlier = 60
        for part, window in (("morning", (13 * 60, None)), ("afternoon", (None, 13 * 60)), ("evening", (None, 17 * 60))):
            if r.take(rf"(?:free|empty|clear) {part}|{part} (?:(?:of|on) )?(?:; )?(?:free|off|empty)|(?:keep|leave) (?:the )?{part} free"):
                start_at, end_at = window[0] or start_at, window[1] or end_at
        if start_at is end_at is later is earlier is None:
            return []
        hours = dict(trip["hours"])
        for d in days or range(len(self.state.days)):
            first, last = hours.get(d, PACE[trip["pace"]])
            window = (start_at if start_at is not None else first + (later or 0), end_at if end_at is not None else last - (earlier or 0))
            if window[1] - window[0] < 60:
                raise PlanError("That leaves less than an hour for the day.")
            hours[d] = window
        return [self.attempt({}, hours=hours), self.attempt({}, "Some stops do not fit the new hours.", others="fewer", hours=hours)]

    def cheaper(self, days: list[int]) -> list[Attempt]:
        state = self.state
        if not days:
            stay = (state.hotel.price * (len(state.days) - 1) * -(-state.travellers // 2)) if state.hotel else Decimal(0)
            total = stay + sum((state.cost(d) for d in range(len(state.days))), Decimal(0))
            if not total:
                raise PlanError("This trip is already free.")
            budgets = [max(Decimal(1), (total * share).quantize(Decimal(1))) for share in (Decimal("0.8"), Decimal("0.9"))]
            return [self.attempt({}, keep_hotel=False, others="any", budget=b) for b in budgets]
        costs = {d: state.cost(d) for d in days}
        if not any(costs.values()):
            raise PlanError(f"Day {days[0] + 1} is already free." if len(days) == 1 else "Those days are already free.")
        free = {d: frozenset(i.id for i in state.days[d] if not i.price) for d in days}
        rules = lambda share, keep: {d: DayRule(keep=free[d] if keep else frozenset(), max_cost=(costs[d] * share).quantize(Decimal("0.01"))) for d in days}
        return [self.attempt(rules(Decimal("0.6"), True)), self.attempt(rules(Decimal("0.6"), False)), self.attempt(rules(Decimal("0.99"), False))]

    def cheaper_stop(self, day: int, item: Item) -> list[Attempt]:
        if not item.price:
            raise PlanError(f"{item.name} is already free.")
        return self.replace_stop(day, item, ("cheaper", lambda i: (i.price or 0) < item.price))

    def pace(self, days: list[int], pace: str) -> list[Attempt]:
        everyone, trip = days or range(len(self.state.days)), self.state.trip
        hours = {d: h for d, h in trip["hours"].items() if d not in everyone}
        extra: dict[str, Any] = {"hours": hours} if days else {"hours": hours, "pace": pace}
        if days:
            hours |= {d: PACE[pace] for d in days}
        if pace == "packed":
            return [self.attempt({d: DayRule(keep=self.ids(d)) for d in everyone}, **extra), self.attempt({d: DayRule() for d in everyone}, **extra)]
        other = lambda d: frozenset(i.id for i in self.local if i not in self.state.days[d])
        return [self.attempt({d: DayRule(without=other(d), max_stops=max(1, len(self.state.days[d]) - 1)) for d in everyone}, **extra)]

    def remove(self, days: list[int]) -> list[Attempt]:
        text = whole(REMOVE).sub(" ", self.r.text)
        matches = self.target(text, days)
        general = self.r.has(words("no|avoid|dont like|do not like|don t like|dont want|do not want|don t want")) and not self.r.has("the")
        every = general and not self.named(text, [i for _, i in matches]) or whole(words("museums|temples|forts|beaches|markets|bars|clubs|restaurants|all|any|every|anything")).search(text)
        if every and not days:
            themes, _ = read_themes(text)
            themes = [t for t in themes if t not in TYPES and t != "budget"]
            if themes:
                gone = frozenset(i.id for _, i in matches)
                hit = {d for d, _ in matches}
                rules = {d: DayRule(keep=self.ids(d) - gone) for d in hit}
                avoid = list(dict.fromkeys([*self.state.trip["avoid"], *themes]))
                wanted = [t for t in self.state.trip["themes"] if t not in themes]
                return [self.attempt(rules, avoid=avoid, themes=wanted), self.attempt({d: DayRule() for d in hit}, avoid=avoid, themes=wanted)]
        if not matches:
            raise PlanError(f"I could not find that in this plan. Use the name on the card, such as {self.sample()}.")
        chosen = matches if every else matches[:1]
        gone = {i.id for _, i in chosen}
        return [self.attempt({d: DayRule(only=self.ids(d) - gone) for d, _ in chosen}, exclude=[*self.state.trip["exclude"], *gone][-50:])]

    def details(self) -> list[Attempt]:
        """A new budget, group size or first day."""
        r, state, trip, changed = self.r, self.state, Trip(), {}
        city = self.catalog.cities[state.trip["city_id"]]
        trip.city = city
        start, _ = read_dates(r, self.today)
        if start:
            changed["start_date"] = start
        people = read_travellers(r, trip.notes)
        if people and people != state.travellers:
            changed["travellers"] = max(min(people, MAX_TRAVELLERS), 1 + len(state.trip["companions"]))
        trip.travellers, trip.days = changed.get("travellers", state.travellers), len(state.days)
        budget = read_budget(r, trip, self.catalog.currencies[city.id], state.travellers)
        if budget:
            changed["budget"] = budget
        if not changed:
            if trip.notes:
                raise PlanError(trip.notes[0])
            return []
        note = " ".join(trip.notes)
        return [self.attempt({}, note, **changed), self.attempt({}, note, others="fewer", **changed), self.attempt({}, note, keep_hotel=False, others="any", **changed)]

    def add(self, days: list[int], wanted) -> list[Attempt]:
        label, test = wanted
        options = self.new(test)
        if not options:
            here = [i for day in self.state.days for i in day if test(i)]
            raise PlanError(f"The plan already has every match for “{label}”: {names(here)}." if here else f"I found nothing for “{label}” here.")
        order = days or sorted(range(len(self.state.days)), key=lambda d: len(self.state.days[d]))
        return [
            *(self.attempt({d: DayRule(keep=self.ids(d), one_of=options)}) for d in order),
            *(self.attempt({d: DayRule(nearly=self.ids(d), one_of=options)}, f"Day {d + 1} was full, so one stop had to go.") for d in order),
            *(self.attempt({d: DayRule(one_of=options)}, f"Day {d + 1} was full, so something else had to go.") for d in order),
        ]


def read_edit(catalog: Catalog, text: str, state: State, today: date) -> list[Attempt]:
    """Attempts for one request, best first. Raises PlanError with a message for the traveller."""
    return Edit(catalog, text, state, today).attempts()


def replace_one(catalog: Catalog, item_id: str, state: State, today: date) -> list[Attempt]:
    """The X on a card: something else in place of one stop."""
    for day, items in enumerate(state.days):
        for item in items:
            if item.id == item_id:
                return Edit(catalog, "", state, today).replace_stop(day, item)
    raise PlanError("That stop is not in this plan.")


def describe(before: State, after: State, money: Callable[[Decimal], str]) -> list[str]:
    """What actually changed, day by day."""
    notes, old, new = [], before.trip, after.trip
    if old["travellers"] != new["travellers"]:
        notes.append(f"The plan is now for {new['travellers']} {'person' if new['travellers'] == 1 else 'people'}.")
    if old["start_date"] != new["start_date"]:
        notes.append(f"The trip now starts on {new['start_date'].strftime('%A')} {new['start_date'].day} {new['start_date'].strftime('%B')}.")
    if before.hotel and after.hotel and before.hotel.id != after.hotel.id:
        notes.append(f"You now stay at {after.hotel.name} instead of {before.hotel.name}.")
    if len(before.days) != len(after.days):
        notes.append(f"The trip is now {len(after.days)} {'day' if len(after.days) == 1 else 'days'}.")
        return notes
    windows = lambda trip: [tuple(trip["hours"].get(n, PACE[trip["pace"]])) for n in range(len(after.days))]
    clock = lambda window: " to ".join(f"{t // 60:02d}:{t % 60:02d}" for t in window)
    was_open, now_open = windows(old), windows(new)
    if was_open != now_open and len(set(now_open)) == 1 and len(now_open) > 1:
        notes.append(f"Every day now runs from {clock(now_open[0])}.")
        was_open = now_open
    for n, (was, now) in enumerate(zip(before.days, after.days)):
        if was_open[n] != now_open[n]:
            notes.append(f"Day {n + 1} now runs from {clock(now_open[n])}.")
        gone, added = [i for i in was if i not in now], [i for i in now if i not in was]
        if gone or added:
            words_ = []
            for new_, old_ in [(a, next((g for g in gone if g.name == a.name), None)) for a in added]:
                if old_ in gone:  # different places often share a name, such as the three called Jaipur Bazaar
                    gone.remove(old_)
                    added.remove(new_)
                    price = f" ({money(new_.price or Decimal(0))} each instead of {money(old_.price or Decimal(0))})" if new_.price != old_.price else ""
                    words_.append(f"switched to another place called {new_.name}{price}")
            words_ += [f"added {names(added)}"] if added else []
            words_ += [f"took out {names(gone)}"] if gone else []
            a, b = before.cost(n), after.cost(n)
            price = f" It now costs {money(b)} instead of {money(a)}." if a != b else ""
            notes.append(f"Day {n + 1}: {' and '.join(words_)}.{price}")
    return notes
