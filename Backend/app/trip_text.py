"""Reads a trip from one sentence in English, Hindi or Hindi in Latin letters.

    read_trip(catalog, "3 days in Jaipur under ₹15,000 with kids", today)

Plain rules, no outside service. Dates are read first, then days, people and money, and each part is
removed once read, so no number is used twice. Whatever is missing stays None, and whatever was assumed
or could not be used is explained in `notes`.
"""
import difflib
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from app.planner import MAX_DAYS
from app.recommender.catalog import Catalog, City
from app.recommender.query import TYPES, WORDS

MAX_TRAVELLERS = 10


def normalise(text: str) -> str:
    """Lower case, 0-9 digits, one space between words, and one spelling for Hindi letters written two ways."""
    text = unicodedata.normalize("NFD", text.lower()).replace("\u093c", "").replace("\u0901", "\u0902")
    text = "".join(c for c in text if not 0x300 <= ord(c) <= 0x36F)  # accents
    text = "".join(str(unicodedata.digit(c)) if c.isdigit() else c for c in text)
    text = re.sub(r"(?<=\d),(?=\d)", "", text)
    text = re.sub(r"(\d{4})-(\d\d?)-(\d\d?)", r" \3 / \2 / \1 ", text)
    text = re.sub(r"(\d)\s*[-–—]\s*(?=\d)", r"\1 to ", text)
    text = re.sub(r"(?<=\d)(?:st|nd|rd|th)\b", "", text)
    text = re.sub(r"(?<!\d)\.|\.(?!\d)", " ; ", text)
    text = re.sub(r"[,;:!?।()&+]", " ; ", text)
    text = re.sub(r"([₹$€£/])", r" \1 ", text)
    text = re.sub(r"(?<=\d)(?=[^\W\d])", " ", text)
    kept = (c if unicodedata.category(c)[0] in "LNM" or c in " ;.₹$€£/" else " " for c in text)
    return " ".join("".join(kept).split())


def words(text: str) -> str:
    """An alternation of whole words or phrases separated by '|', normalised like the request."""
    return "|".join(re.escape(normalise(w)) for w in sorted(text.split("|"), key=len, reverse=True))


def whole(pattern: str) -> re.Pattern:
    # \b breaks inside Hindi words, because vowel signs do not count as word characters.
    return re.compile(rf"(?<!\S)(?:{pattern})(?!\S)")


NUMBERS = {
    normalise(word): Decimal(value)
    for value, names in {
        "1": "one एक ek", "2": "two दो do", "3": "three तीन teen", "4": "four चार char chaar", "5": "five पाँच पांच paanch panch",
        "6": "six छह छः छे chhe chheh", "7": "seven सात saat", "8": "eight आठ aath", "9": "nine नौ nau", "10": "ten दस das",
        "12": "twelve बारह barah", "15": "fifteen पंद्रह पन्द्रह pandrah", "20": "twenty बीस bees", "25": "पच्चीस pachees pachis",
        "30": "thirty तीस tees", "35": "पैंतीस", "40": "forty चालीस chalis chalees", "50": "fifty पचास pachas pachaas",
        "60": "sixty साठ saath", "70": "seventy सत्तर", "75": "पचहत्तर", "80": "eighty अस्सी", "90": "ninety नब्बे",
        "1.5": "डेढ़ dedh", "2.5": "ढाई dhai",
    }.items()
    for word in names.split()
}
NUM = rf"\d+(?:\.\d+)?|{'|'.join(sorted(NUMBERS, key=len, reverse=True))}"
SCALES = {"k": 1000, "thousand": 1000, "हज़ार": 1000, "hazaar": 1000, "hazar": 1000, "hajar": 1000, "hajaar": 1000,
          "lakh": 10**5, "lakhs": 10**5, "lac": 10**5, "लाख": 10**5}
SCALES = {normalise(k): v for k, v in SCALES.items()}

DAY = words("day|days|d|दिन|दिनों|दिवसीय|din|dino|dinon")
NIGHT = words("night|nights|रात|रातें|रातों|raat|raatein|raaton")
WEEK = words("week|weeks|हफ़्ता|हफ़्ते|सप्ताह|hafta|hafte")
MONTHS = [
    "january|jan|जनवरी", "february|feb|फ़रवरी|farvari", "march|mar|मार्च", "april|apr|अप्रैल", "may|मई", "june|jun|जून",
    "july|jul|जुलाई", "august|aug|अगस्त", "september|sep|sept|सितंबर|सितम्बर", "october|oct|अक्टूबर|अक्तूबर",
    "november|nov|नवंबर|नवम्बर", "december|dec|दिसंबर|दिसम्बर",
]
MONTH = "|".join(f"(?P<m{{n}}_{i}>{words(m)})" for i, m in enumerate(MONTHS, 1))
WEEKDAYS = [
    "monday|सोमवार|somvar", "tuesday|मंगलवार|mangalvar", "wednesday|बुधवार|budhvar", "thursday|गुरुवार|guruvar",
    "friday|शुक्रवार|shukravar", "saturday|शनिवार|shanivar", "sunday|रविवार|इतवार|ravivar",
]
TO = words("to|till|until|से|se")

LATIN_HINDI = {
    "religious": "mandir tirth", "food": "khana khane", "family": "bachche bachchon bachchen parivar", "beach": "samudra",
    "nature": "jheel pahad pahaad pahadon", "shopping": "kharidari bazaar", "heritage": "kila qila mahal", "quiet": "shant shaant",
    "crowded": "bheed bhid", "budget": "sasta saste sasti", "adventure": "trekking",
}
EXTRA = {"heritage": "महल क़िला", "nature": "पहाड़ झरन", "beach": "समुद्र", "shopping": "बाज़ार", "budget": "economical inexpensive"}
_EXACT: dict[str, set[str]] = {}
_PREFIX: list[tuple[str, str]] = []
for source in (WORDS, LATIN_HINDI, EXTRA):
    for concept, listed in source.items():
        for word in listed.split():
            if concept in TYPES or word in ("budget", "बजट"):  # "budget 20000" is an amount, not a wish for cheap places
                continue
            if word.isascii():
                _EXACT.setdefault(word, set()).add(concept)
            else:
                _PREFIX.append((normalise(word), concept))
BEFORE = set(normalise("no not without avoid avoiding except never skip less बिना कम bina kam").split())
AFTER = set(normalise("नहीं मत दूर बचना nahi nahin mat door").split())

ALIASES = {
    "Jaipur": "जयपुर", "Udaipur": "उदयपुर", "Jodhpur": "जोधपुर", "Jaisalmer": "जैसलमेर", "Agra": "आगरा|आगरे",
    "Varanasi": "वाराणसी|बनारस|काशी|banaras|benares|kashi", "Lucknow": "लखनऊ", "New Delhi": "दिल्ली|नई दिल्ली|delhi|dilli",
    "Amritsar": "अमृतसर", "Shimla": "शिमला|simla", "Manali": "मनाली", "Rishikesh": "ऋषिकेश", "Nainital": "नैनीताल",
    "Leh": "लेह|लद्दाख|ladakh", "Srinagar": "श्रीनगर|कश्मीर|kashmir", "Mumbai": "मुंबई|मुम्बई|bombay", "Pune": "पुणे|poona",
    "Aurangabad": "औरंगाबाद", "Ahmedabad": "अहमदाबाद", "Bhuj": "भुज|kutch", "Panaji": "पणजी|गोवा|goa|panjim",
    "Bengaluru": "बेंगलुरु|बेंगलुरू|बैंगलोर|बंगलौर|bangalore", "Mysuru": "मैसूर|मैसूरु|mysore", "Hampi": "हम्पी|हंपी", "Gokarna": "गोकर्ण",
    "Chennai": "चेन्नई|madras", "Madurai": "मदुरै|मदुरई", "Ooty": "ऊटी|udhagamandalam", "Pondicherry": "पुडुचेरी|पांडिचेरी|puducherry|pondy",
    "Thanjavur": "तंजावुर|तंजौर|tanjore", "Kochi": "कोच्चि|कोचीन|cochin", "Alleppey": "अलेप्पी|अलाप्पुझा|alappuzha", "Munnar": "मुन्नार",
    "Thiruvananthapuram": "तिरुवनंतपुरम|त्रिवेंद्रम|trivandrum", "Wayanad": "वायनाड", "Hyderabad": "हैदराबाद",
    "Visakhapatnam": "विशाखापत्तनम|विशाखापट्टनम|vizag", "Tirupati": "तिरुपति", "Kolkata": "कोलकाता|कलकत्ता|calcutta",
    "Darjeeling": "दार्जिलिंग", "Puri": "पुरी", "Bhubaneswar": "भुवनेश्वर|bhubaneshwar", "Guwahati": "गुवाहाटी", "Shillong": "शिलांग|शिलॉन्ग",
    "Gangtok": "गंगटोक|गैंगटॉक", "Colombo": "कोलंबो", "Kandy": "कैंडी", "Kathmandu": "काठमांडू", "Pokhara": "पोखरा", "Thimphu": "थिम्पू",
    "Male": "माले|मालदीव|maldives", "Dubai": "दुबई", "Abu Dhabi": "अबू धाबी", "Doha": "दोहा|qatar", "Singapore": "सिंगापुर",
    "Bangkok": "बैंकॉक", "Kuala Lumpur": "कुआलालंपुर|kl", "Bali": "बाली", "Kyoto": "क्योटो", "Zurich": "ज्यूरिख",
}
CURRENCIES = {
    "INR": "₹|rs|inr|rupee|rupees|रुपये|रुपए|रुपया|रुपयों|रु|rupaye|rupay", "AED": "aed|dirham|dirhams", "JPY": "jpy|yen", "LKR": "lkr",
    "NPR": "npr", "BTN": "btn|ngultrum", "MVR": "mvr|rufiyaa", "QAR": "qar|riyal|riyals", "SGD": "sgd", "THB": "thb|baht",
    "MYR": "myr|ringgit", "IDR": "idr|rupiah", "CHF": "chf|francs", "USD": "$|usd|dollar|dollars|डॉलर", "EUR": "€|eur|euro|euros",
    "GBP": "£|gbp|pounds",
}
# normalise() would turn a lone symbol into itself, so symbols need no special handling here.
MARK = "|".join(f"(?P<{{side}}{code}>{words(names)})" for code, names in CURRENCIES.items())


@dataclass
class Trip:
    city: City | None = None
    days: int | None = None
    start: date | None = None
    travellers: int | None = None
    pace: str | None = None
    budget: Decimal | None = None  # whole trip, in the city's currency
    themes: list[str] = field(default_factory=list)
    avoid: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def value(word: str) -> Decimal:
    return NUMBERS[word] if word in NUMBERS else Decimal(word)


class Reader:
    """The request, with each part blanked out once it has been read."""

    def __init__(self, text: str) -> None:
        self.text = normalise(text)

    def take(self, pattern: str) -> re.Match | None:
        if found := whole(pattern).search(self.text):
            self.text = f"{self.text[:found.start()]} ; {self.text[found.end():]}"
            self.text = " ".join(self.text.split())
        return found

    def has(self, pattern: str) -> bool:
        return whole(pattern).search(self.text) is not None


def _month(match: re.Match, n: int = 1) -> int:
    return next(i for i in range(1, 13) if match.group(f"m{n}_{i}"))


def _on(day: int, month: int, year: int | None, today: date) -> date | None:
    """That date, in the coming year unless one is given. None when it does not exist or is over."""
    for candidate in [year] if year else [today.year, today.year + 1]:
        try:
            found = date(candidate, month, day)
        except ValueError:
            continue
        if found >= today:
            return found
    return None


def read_dates(r: Reader, today: date) -> tuple[date | None, int | None]:
    """The first day, and the number of days when the request gives a range or a weekend."""
    m1, m2, day = MONTH.replace("{n}", "1"), MONTH.replace("{n}", "2"), r"(?P<d>\d\d?)"
    year = r"(?: (?P<y>20\d\d))?"
    counted = rf"(?! (?:{DAY}|{NIGHT}|{WEEK}|{PEOPLE}|{ADULTS}|{KIDS}|{'|'.join(SCALES)})(?!\S))"
    if m := r.take(rf"{day} / (?P<mo>\d\d?)(?: / (?P<y>\d{{4}}))?"):
        return _on(int(m["d"]), int(m["mo"]), int(m["y"] or 0) or None, today), None
    for pattern in (
        rf"{day} (?:{m1}) (?:{TO}) (?P<e>\d\d?) (?:{m2}){year}", rf"{day} (?:{TO}) (?P<e>\d\d?) (?:{m2}){year}",
        rf"(?:{m2}) {day} (?:{TO}) (?P<e>\d\d?){counted}{year}",
    ):
        if m := r.take(pattern):
            y = int(m["y"] or 0) or None
            start = _on(int(m["d"]), _month(m) if "m1_1" in m.groupdict() else _month(m, 2), y, today)
            end = _on(int(m["e"]), _month(m, 2), y, start) if start else None
            return start, (end - start).days + 1 if end else None
    for pattern in (rf"{day} (?:of )?(?:{m1}){year}", rf"(?:{m1}) {day}{counted}{year}"):
        if m := r.take(pattern):
            return _on(int(m["d"]), _month(m), int(m["y"] or 0) or None, today), None

    if r.take(words("day after tomorrow|परसों|parso|parson")):
        return today + timedelta(2), None
    if r.take(words("tomorrow|कल|kal")):
        return today + timedelta(1), None
    if r.take(words("today|आज|aaj")):
        return today, None
    saturday = today + timedelta((5 - today.weekday()) % 7)
    weekend = words("weekend|वीकेंड|वीकएंड")
    if r.take(rf"(?:{words('this|coming|इस|is')}) (?:{weekend})"):
        return saturday, 2
    if r.take(rf"(?:{words('next|अगले|agle')}) (?:{weekend})"):
        return saturday + timedelta(7), 2
    if r.take(rf"{words('long')} (?:{weekend})"):
        return None, 3
    if r.take(weekend):
        return None, 2
    if r.take(rf"(?:{words('next|अगले|agle')}) (?:{WEEK})"):
        return today + timedelta(7), None
    if r.take(rf"(?:{words('next|अगले|agle')}) (?:{words('month|महीने|माह|mahine')})"):
        return date(today.year + today.month // 12, today.month % 12 + 1, 1), None
    for number, names in enumerate(WEEKDAYS):
        if r.take(rf"(?:{words('next|on|this|अगले|agle')} )?(?:{words(names)})"):
            return today + timedelta((number - today.weekday() - 1) % 7 + 1), None
    here = words("में|mein|me|के महीने में")
    if m := r.take(rf"(?:{words('in|during|early|next|this')}) (?:{m1}){year}") or r.take(rf"(?:{m1}){year} (?:{here})"):
        return _on(1, _month(m), int(m["y"] or 0) or None, today), None
    return None, None


def read_days(r: Reader) -> int | None:
    adjective = rf"(?:{words('full|whole|more|पूरे|poore')})"
    nights = r.take(rf"(?P<n>{NUM}) (?:{NIGHT})")
    if m := r.take(rf"(?P<n>{NUM}) (?:{adjective} )?(?:{DAY})"):
        return int(value(m["n"]))
    if nights:
        return int(value(nights["n"])) + 1
    if m := r.take(rf"(?P<n>{NUM}|a) (?:{WEEK})"):
        return 7 if m["n"] == "a" else int(value(m["n"]) * 7)
    if m := r.take(rf"(?P<n>{NUM}) and a half (?:{DAY})"):
        return int(value(m["n"])) + 1
    if r.take(words("a couple of days|couple of days")):
        return 2
    if r.take(words("day trip|just the day|for the day|for a day|a day|half day|half a day")):
        return 1
    return None


PEOPLE = words("people|persons|person|travellers|travelers|members|guests|pax|of us|लोग|लोगों|व्यक्ति|व्यक्तियों|log|logo|logon")
FRIENDS = words("friends|दोस्त|दोस्तों|dost|doston")
ADULTS = words("adults|adult|वयस्क|बड़े")
KIDS = words("kids|kid|children|child|बच्चे|बच्चों|बच्चा|bachche|bachchon|bachcha|bachhe")
PER_PERSON = words("per person|per head|a head|each|pp|प्रति व्यक्ति|हर व्यक्ति|per vyakti")
WITH = words("with|के साथ|साथ|ke saath|ke sath")


def read_travellers(r: Reader, notes: list[str]) -> int | None:
    if m := r.take(rf"(?:{words('family|group|party|gang')}) of (?P<n>{NUM})"):
        return int(value(m["n"]))
    if m := r.take(rf"(?P<n>{NUM}) couples"):
        return 2 * int(value(m["n"]))
    adults = r.take(rf"(?P<n>{NUM}) (?:{ADULTS})")
    kids = r.take(rf"(?P<n>{NUM}) (?:(?:{words('small|young|little|छोटे|chhote')}) )?(?:{KIDS})")
    one_child = kids is None and r.has(words("a child|a kid|a baby|my son|my daughter|our son|our daughter|बेटे|बेटी|bete|beti"))
    some_kids = kids is None and not one_child and r.has(KIDS)
    if adults is None and (m := r.take(rf"(?P<n>{NUM}) (?:{PEOPLE})")):
        return int(value(m["n"]))

    companions = 0
    if m := r.take(rf"with (?:my )?(?P<n>{NUM}) (?:{FRIENDS})") or r.take(rf"(?P<n>{NUM}) (?:{FRIENDS}) (?:{WITH})"):
        companions += int(value(m["n"]))
    elif m := r.take(rf"(?P<n>{NUM}) (?:\S+ )?(?:{FRIENDS})"):
        return int(value(m["n"]))
    if r.has(words("wife|husband|spouse|partner|girlfriend|boyfriend|fiance|fiancee|couple|honeymoon|romantic|"
                   "पत्नी|पति|हनीमून|patni|pati|biwi|honeymoon")):
        companions += 1
    if r.has(words("parents|माता पिता|मम्मी पापा|माँ बाप|mata pita|mummy papa")):
        companions += 2
    elif r.has(words("mother|mom|mum|father|dad|माँ|पिता|maa|papa")):
        companions += 1
    if r.has(words("a friend|my friend|my best friend|brother|sister|भाई|बहन|bhai|behen")):
        companions += 1

    children = int(value(kids["n"])) if kids else 1 if one_child else 2 if some_kids else 0
    if adults:
        grown = int(value(adults["n"]))
    elif companions:
        grown = 1 + companions
    elif children:
        grown = 2
    elif r.has(words("solo|alone|myself|by myself|single|अकेले|अकेला|अकेली|akele|akela|akeli")):
        return 1
    elif m := r.take(rf"for (?P<n>{NUM})(?= ;|$)"):
        return int(value(m["n"])) if value(m["n"]) <= 20 else None
    else:
        return None
    if some_kids:
        notes.append(f"You did not say how many children, so I counted {grown} {'adult' if grown == 1 else 'adults'} and 2 children.")
    return grown + children


def read_budget(r: Reader, trip: Trip, currency: str | None, usual_travellers: int) -> Decimal | None:
    before = words("under|below|within|less than|upto|up to|max|maximum|at most|budget|budget of|budget is|budget around|around|about|"
                   "spend|spending|have|with|for|बजट|budget hai")
    after = words("के अंदर|के भीतर|तक|से कम|में|का बजट|ke andar|ke bhitar|tak|se kam|mein|me|ka budget|budget|total")
    left, right = MARK.replace("{side}", "l"), MARK.replace("{side}", "r")
    amount = rf"(?P<cue>(?:{before}) )?(?:(?:{left}) )?(?P<n>{NUM})(?: (?P<s>{'|'.join(SCALES)}))?(?: (?:{right}))?(?P<tail> (?:{after}))?"
    best, best_weight = None, 0
    for m in whole(amount).finditer(r.text):
        marks = {k[1:] for k, v in m.groupdict().items() if v and k[1:] in CURRENCIES}
        number = value(m["n"]) * SCALES.get(m["s"], 1)
        if re.fullmatch(r"20[2-9]\d", m["n"]) and not marks and not m["s"]:
            continue  # a year
        # A bare number needs to look like money: large, or next to a word such as "under".
        weight = 4 * bool(marks) + 3 * bool(m["s"]) + 2 * (number >= 1000) + (bool(m["cue"] or m["tail"]) and number >= 100)
        if weight > best_weight and 0 < number <= 10**7:
            best, best_weight, best_marks, best_number = m, weight, marks, number
    if best is None:
        return None
    r.text = f"{r.text[:best.start()]} ; {r.text[best.end():]}"
    named = next(iter(best_marks), None)
    if currency and named and named != currency:
        trip.notes.append(f"Prices in {trip.city.name} are in {currency} and I have no exchange rates, so I left the budget out.")
        return None
    if r.has(PER_PERSON):
        people = trip.travellers or usual_travellers
        trip.notes.append(f"I multiplied the budget per person by {people} {'traveller' if people == 1 else 'travellers'}.")
        best_number *= people
    if r.has(rf"(?:{words('per|a|every|प्रति|हर|har')}) (?:{DAY})") and trip.days:
        trip.notes.append(f"I multiplied the budget per day by {trip.days} days.")
        best_number *= trip.days
    return best_number.quantize(Decimal(1))


def read_city(r: Reader, text: str, catalog: Catalog, notes: list[str]) -> City | None:
    names = {normalise(alias): c for c in catalog.cities.values() for alias in [c.name, *filter(None, ALIASES.get(c.name, "").split("|"))]}
    if not re.search(r"\bMal[eé]\b", text):
        names.pop("male", None)  # the English word, unless it is written as a name
    found = [(m.start(), m.end(), names[m.group()]) for m in whole("|".join(sorted(names, key=len, reverse=True))).finditer(r.text)]
    if not found:  # a small spelling mistake
        for m in re.finditer(r"\S+", r.text):
            if len(m.group()) >= 5 and not m.group() in _EXACT and (close := difflib.get_close_matches(m.group(), names, 1, 0.84)):
                found.append((m.start(), m.end(), names[close[0]]))
    origin = lambda a, b: whole(rf"(?:{words('from|leaving|live in|living in|based in')})$").search(r.text[:a].rstrip()) or re.match(
        rf"\s*(?:{words('से|se')})(?!\S)", r.text[b:]
    )
    goals = list(dict.fromkeys(c.id for a, b, c in found if not origin(a, b)))
    if not goals:
        notes.append("I could not find the city. Choose one of the 60 cities in the list.")
        return None
    if len(goals) > 1:
        others = " and ".join(catalog.cities[g].name for g in goals[1:])
        notes.append(f"A plan covers one city, so I used {catalog.cities[goals[0]].name} and left out {others}.")
    for a, b, _ in reversed(found):
        r.text = f"{r.text[:a]} ; {r.text[b:]}"
    r.text = " ".join(r.text.split())
    return catalog.cities[goals[0]]


def read_themes(text: str) -> tuple[list[str], list[str]]:
    wanted, unwanted = {}, {}
    for clause in re.split(r" ; | (?:but|लेकिन|पर|lekin|par) ", f" {normalise(text)} "):
        tokens = clause.split()
        for n, token in enumerate(tokens):
            concepts = _EXACT.get(token, set()) if token.isascii() else {c for p, c in _PREFIX if token.startswith(p)}
            refused = BEFORE & set(tokens[max(0, n - 2) : n]) or AFTER & set(tokens[n + 1 : n + 3])
            if refused and "religious" in concepts:
                concepts = {"religious"}  # "no temples" says nothing against forts and palaces
            (unwanted if refused else wanted).update(dict.fromkeys(sorted(concepts)))
    return list(wanted), [c for c in unwanted if c not in wanted and c != "budget"]


def read_pace(r: Reader) -> str | None:
    rushed = words("rushed|hectic|packed|busy|tiring|fast|hurried")
    if r.has(rf"(?:not|nothing|no|without)(?: (?:too|very|be|being))? (?:{rushed})") or r.has(
        words("relaxed|relaxing|slow|easy|leisurely|laid back|unhurried|आराम|आराम से|सुकून|aaram|aaram se|sukoon")
    ):
        return "relaxed"
    if r.has(words("packed|hectic|action packed|fast paced|as much as possible|see everything|ज़्यादा से ज़्यादा|zyada se zyada")):
        return "packed"
    return None


def read_trip(catalog: Catalog, text: str, today: date, usual_travellers: int = 2) -> Trip:
    trip, r = Trip(), Reader(text)
    trip.themes, trip.avoid = read_themes(text)
    trip.pace = read_pace(r)
    trip.city = read_city(r, text, catalog, trip.notes)
    trip.start, ranged = read_dates(r, today)
    trip.days = read_days(r) or ranged
    if trip.days and trip.days > MAX_DAYS:
        trip.notes.append(f"A plan covers up to {MAX_DAYS} days, so I shortened it from {trip.days}.")
        trip.days = MAX_DAYS
    trip.travellers = read_travellers(r, trip.notes)
    if trip.travellers and trip.travellers > MAX_TRAVELLERS:
        trip.notes.append(f"A plan covers up to {MAX_TRAVELLERS} travellers.")
        trip.travellers = MAX_TRAVELLERS
    trip.budget = read_budget(r, trip, catalog.currencies[trip.city.id] if trip.city else None, usual_travellers)
    return trip
