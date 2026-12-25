"""Turns a free-text request (English, Hindi, Tamil or Malayalam) into structured intent."""
import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from app.recommender.catalog import Catalog, City, tokenize

# concept -> words that express it. Indic entries are prefixes, which copes with case endings.
WORDS: dict[str, str] = {
    "hotel": "hotel hotels stay stays accommodation room rooms होटल ठहर ஹோட்டல் தங்கு ഹോട്ടൽ താമസ",
    "poi": "attraction attractions sightseeing activity activities spot area स्थल जगह இடங்கள் സ്ഥലങ്ങ",
    "package": "package packages tour tours itinerary पैकेज தொகுப்பு പാക്കേജ",
    "homestay": "homestay homestays guesthouse होमस्टे ஹோம்ஸ்டே ഹോംസ്റ്റേ",
    "resort": "resort resorts रिसॉर्ट ரிசார்ட் റിസോർട്ട",
    "hostel": "hostel hostels हॉस्टल",
    "apartment": "apartment apartments",
    "boutique": "boutique",
    "heritage": "heritage historic history fort forts palace palaces temple temples monument monuments ruins "
    "ऐतिहासिक किला வரலா கோட்டை ചരിത്ര കോട്ട",
    "nature": "nature mountain mountains lake lakes waterfall waterfalls garden gardens hill hills प्रकृति झील இயற்கை പ്രകൃതി",
    "beach": "beach beaches seaside coast water समुद्र बीच கடற்கரை ബീച്ച കടൽത്തീര",
    "food": "food foodie restaurant restaurants cuisine eat खाना भोजन உணவு ഭക്ഷണ",
    "adventure": "adventure trek trekking hike hiking rafting रोमांच ट्रेक சாகச மலையேற்ற സാഹസിക",
    "wellness": "wellness yoga spa ayurveda योग आयुर्वेद யோகா യോഗ",
    "nightlife": "nightlife bar bars club clubs party",
    "shopping": "shopping bazaar bazaars market markets mall खरीदारी बाज़ार ஷாப்பிங் ഷോപ്പിംഗ",
    "museum": "museum museums art gallery संग्रहालय அருங்காட்சியக മ്യൂസിയ",
    "wildlife": "wildlife safari birding sanctuary वन्यजीव வனவிலங்கு വന്യജീവി",
    "religious": "religious pilgrimage pilgrim temple temples मंदिर तीर्थ கோயில் ക്ഷേത്ര",
    "viewpoint": "viewpoint views",
    "honeymoon": "honeymoon romantic हनीमून தேனிலவு ഹണിമൂൺ",
    "family": "family kids children child परिवार बच्च குடும்ப കുടുംബ",
    "quiet": "quiet peaceful calm serene शांत அமைதி ശാന്ത",
    "crowded": "crowded busy crowds भीड़",
    "sunrise": "sunrise सूर्योदय",
    "sunset": "sunset सूर्यास्त",
    "accessible": "wheelchair accessible accessibility व्हीलचेयर சக்கர",
    "budget": "budget cheap affordable सस्त बजट மலிவ വിലകുറഞ്ഞ",
}
TYPES = {"hotel", "poi", "package"}
STAY_KINDS = {"homestay", "resort", "hostel", "apartment"}
PLACE_KINDS = {"nature", "beach", "food", "nightlife", "shopping", "museum", "wildlife", "religious", "viewpoint"}
# Concepts which an item expresses under a different name in the dataset.
ALIASES = {
    "homestay": {"homestay", "guesthouse"},
    "family": {"family", "family_friendly", "family_rooms"},
    "food": {"food", "food_trail"},
    "religious": {"religious", "pilgrimage"},
}
NEGATIONS = {"not", "no", "without", "avoid", "except", "never"}
APP_CATEGORIES = {
    "relaxation": {"beach_quiet", "wellness", "nature", "quiet"},
    "adventure": {"adventure", "wildlife"},
    "culture": {"heritage", "museum", "religious", "pilgrimage"},
    "wellness": {"wellness"},
    "nightlife": {"nightlife"},
}

_LOOKUP: dict[str, set[str]] = {}
_PREFIXES: list[tuple[str, str]] = []
for _concept, _words in WORDS.items():
    for _word in _words.split():
        if _word.isascii():
            _LOOKUP.setdefault(_word, set()).add(_concept)
        else:
            _PREFIXES.append((tokenize(_word)[0], _concept))


def concepts_in(token: str) -> set[str]:
    if token.isascii():
        return _LOOKUP.get(token, set())
    return {concept for prefix, concept in _PREFIXES if token.startswith(prefix)}


def kinds_for(concept: str) -> set[str]:
    return ALIASES.get(concept, {concept})


def region_key(value: str) -> str:
    return re.sub(r"[\s-]+", " ", value).strip().lower()


@dataclass
class Intent:
    text: str = ""
    terms: list[str] = field(default_factory=list)
    concepts: set[str] = field(default_factory=set)
    excluded: set[str] = field(default_factory=set)
    type: str | None = None
    city: City | None = None
    region: str | None = None
    category: set[str] = field(default_factory=set)
    price_max: Decimal | None = None
    stars_min: int | None = None
    duration_max: int | None = None
    wants_cheap: bool = False


def _number(value: Any) -> Decimal | None:
    try:
        number = Decimal(str(value).replace(",", ""))
    except ArithmeticError:
        return None
    return number if number.is_finite() and number > 0 else None


def parse(catalog: Catalog, text: str | None, filters: dict[str, Any] | None = None) -> Intent:
    text, filters = text or "", filters or {}
    lowered = text.lower()
    intent = Intent(text=text.strip())

    found = [c for c in catalog.cities.values() if re.search(rf"\b{re.escape(c.name.lower())}\b", lowered)]
    if found:
        intent.city = max(found, key=lambda c: len(c.name))
    regions = {region_key(c.region) for c in catalog.cities.values()}
    spaced = f" {region_key(text)} "
    intent.region = max((r for r in regions if f" {r} " in spaced), key=len, default=None)

    if m := re.search(r"(?:under|below|within|less than|upto|up to|max)\s*(?:rs\.?|inr|₹)?\s*(\d[\d,]*)(\s*k\b)?", lowered):
        if not re.match(r"\s*(?:hours?|hrs?|minutes?|mins?|km|days?)\b", lowered[m.end():]):
            amount = _number(m.group(1))
            intent.price_max = amount * 1000 if amount and m.group(2) else amount
    if m := re.search(r"\b([1-5])\s*-?\s*star", lowered):
        intent.stars_min = int(m.group(1))
    if m := re.search(r"\b(\d+|one|two|three|four)\s*(hour|hr|minute|min)", lowered):
        count = {"one": 1, "two": 2, "three": 3, "four": 4}.get(m.group(1)) or int(m.group(1))
        intent.duration_max = count * (60 if m.group(2).startswith("h") else 1)

    # A negation covers the next two meaningful words, and stops at punctuation or "but".
    for clause in re.split(r"[,.;]|\bbut\b", lowered):
        remaining = 0
        for token in tokenize(clause):
            if token in NEGATIONS:
                remaining = 2
                continue
            concepts = concepts_in(token)
            if remaining:
                intent.excluded |= concepts - TYPES
                remaining -= 1
            else:
                intent.concepts |= concepts
                intent.terms.append(token)
    intent.excluded -= intent.concepts

    intent.wants_cheap = "budget" in intent.concepts
    if "package" in intent.concepts or "honeymoon" in intent.concepts:
        intent.type = "package"
    elif "hotel" in intent.concepts or intent.concepts & STAY_KINDS or intent.stars_min:
        intent.type = "hotel"
    elif "poi" in intent.concepts or intent.concepts & PLACE_KINDS:
        intent.type = "poi"
    intent.concepts -= TYPES | {"budget"}

    # Explicit filters win over anything read from the text.
    if filters.get("entity_type") in TYPES:
        intent.type = filters["entity_type"]
    if filters.get("city_id") in catalog.cities:
        intent.city = catalog.cities[filters["city_id"]]
    elif filters.get("city"):
        intent.city = catalog.match_city(str(filters["city"])) or intent.city
    if filters.get("region"):
        intent.region = region_key(str(filters["region"]))
    category = str(filters.get("category") or "").strip().lower()
    if category and category != "all":
        intent.category = APP_CATEGORIES.get(category, {category.replace(" ", "_")})
    intent.price_max = _number(filters.get("price_max") or filters.get("budget")) or intent.price_max
    if stars := _number(filters.get("star_min")):
        intent.stars_min = int(stars)
    if minutes := _number(filters.get("max_duration_minutes")):
        intent.duration_max = int(minutes)
    return intent
