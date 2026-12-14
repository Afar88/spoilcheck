"""No-LLM fallback parser: keywords and regular expressions.

It turns a chat message into a ``Situation``. It is deliberately simple and
conservative: anything it cannot read is left unknown so the rules engine asks
a follow-up question instead of guessing. The LLM parser (``llm.py``) is used
first when a Nebius key is configured; this parser runs when it is not, or
when the LLM output fails validation.
"""

from __future__ import annotations

import re
from datetime import datetime

from . import catalogue as cat
from .models import FoodItem, FoodState, FreezerFill, Situation, Storage
from .timeparse import parse_time

_KNOWN_CITIES = [
    "port harcourt", "benin city", "dar es salaam", "mexico city", "new delhi", "ho chi minh city",
    "lagos", "abuja", "ibadan", "kano", "kaduna", "enugu", "onitsha", "aba", "owerri", "calabar", "uyo",
    "warri", "jos", "ilorin", "abeokuta", "akure", "asaba", "auchi", "benin", "accra", "kumasi", "tamale",
    "nairobi", "mombasa", "kisumu", "kampala", "kigali", "addis ababa", "khartoum", "kinshasa", "lusaka",
    "harare", "dakar", "abidjan", "lome", "cotonou", "freetown", "monrovia", "bamako", "niamey", "ouagadougou",
    "douala", "yaounde", "luanda", "maputo", "johannesburg", "durban", "cairo", "karachi", "lahore", "delhi",
    "mumbai", "chennai", "kolkata", "hyderabad", "bangalore", "bengaluru", "dhaka", "colombo", "manila",
    "jakarta", "bangkok", "kuala lumpur", "singapore", "phoenix", "houston", "miami", "london", "new york",
    "san francisco",
]
_NOT_PLACES = {"the", "a", "my", "our", "i", "freezer", "fridge", "morning", "afternoon", "evening", "night",
               "pot", "kitchen", "house", "home", "room", "nepa", "phcn", "ekedc", "ikedc", "light", "power"}

_OUTAGE_RE = re.compile(
    r"\b(light|lights|power|electricity|nepa|phcn|current|supply)\b[^.?!]{0,25}?\b(went|go|gone|off|cut|took|out|failed|died|left|seized|disconnected)\b"
    r"|\b(blackout|black-out|power cut|power outage|outage|load ?shedding|no light|no power|lights out|light off|power off|out of power)\b",
    re.IGNORECASE,
)
_BACKUP_NO_RE = re.compile(r"\bno (generator|gen|inverter|solar|backup|fuel|diesel|petrol)\b|\bgen(erator)? (is )?(off|spoilt|spoiled|broken|not working)\b", re.IGNORECASE)
_BACKUP_YES_RE = re.compile(
    r"\b(generator|gen|inverter|solar)\b[^.?!]{0,15}\b(is |are )?(on|running|working)\b|\brunning on (the )?(generator|gen|inverter|solar)\b"
    r"|\bfridge (is |was )?(still )?(on|running|working)\b",
    re.IGNORECASE,
)
_VULNERABLE = {
    "baby": r"\b(baby|babies|infant|newborn|new-born|toddler|my \d+[- ]month[- ]old)\b",
    "young child": r"\b(kids?|children|child|my son|my daughter)\b",
    "pregnant": r"\b(pregnant|pregnancy|expecting a baby)\b",
    "elderly": r"\b(elderly|grandma|grandpa|grandmother|grandfather|old (mum|mom|dad|man|woman|parents?)|aged parent|my \d{2}[- ]year[- ]old (mum|mom|dad|mother|father))\b",
    "sick / weak immunity": r"\b(sick|ill|unwell|chemo|chemotherapy|immunocompromised|weak immun\w*|hiv|transplant|diabetic|on dialysis)\b",
}

_FREEZER_RE = re.compile(r"\b(freezer|deep ?freez\w*|in the freeze)\b", re.IGNORECASE)
_FRIDGE_RE = re.compile(r"\b(fridge|refrigerator|refridgerator|frig|refrigerated)\b", re.IGNORECASE)
_HOT_RE = re.compile(r"\b(still (on the )?(fire|heat|boiling|bubbling|hot)|kept hot|keeping it hot|simmering|on low heat)\b", re.IGNORECASE)
_ROOM_RE = re.compile(
    r"\b(counter|countertop|table|on the stove|on the cooker|on the gas|outside|room temperature|left (it |them )?out|out since"
    r"|in the kitchen|cupboard|shelf|cabinet|open air|basket|cooler|food flask|flask|out of the fridge|been out|sitting out|taken out)\b",
    re.IGNORECASE,
)
_ICE_YES_RE = re.compile(r"\b(still (has |have )?(ice|frozen|hard|solid)|ice crystals|still icy)\b", re.IGNORECASE)
_ICE_NO_RE = re.compile(r"\b(thawed|melted|defrosted|soft now|no ice|fully thawed)\b", re.IGNORECASE)
_FULL_RE = re.compile(r"\b(full freezer|freezer (is|was) (full|packed)|packed freezer)\b", re.IGNORECASE)
_HALF_RE = re.compile(r"\b(half[- ]full|half[- ]empty|not (very )?full|almost empty|nearly empty)\b", re.IGNORECASE)
_OPENED_RE = re.compile(r"\b(opened (the |it )?(fridge|freezer|door|it)|door (was |is )?open|kept opening|opened it)\b", re.IGNORECASE)
_CLOSED_RE = re.compile(r"\b(haven'?t opened|have not opened|not opened|didn'?t open|kept (it |the door )?(shut|closed))\b", re.IGNORECASE)
_FEED_STARTED_RE = re.compile(r"\b(baby (drank|started|took|had) (some|part|half)|half[- ]finished|left ?over from (the |a )?feed|from the last feed|after (the |a )?feed)\b", re.IGNORECASE)
_RAW_RE = re.compile(r"\b(raw|uncooked|fresh from the market)\b", re.IGNORECASE)
_FROZEN_RE = re.compile(r"\bfrozen\b", re.IGNORECASE)
_COOKED_RE = re.compile(r"\b(cooked|fried|boiled|grilled|roasted|made|leftover|left over|prepared)\b", re.IGNORECASE)
_RESET_RE = re.compile(r"^\s*(reset|start over|new|clear|restart|/start|/reset)\s*[.!]?\s*$", re.IGNORECASE)
_POWER_BACK_RE = re.compile(r"\b(light|power|nepa|electricity|current) (is |has )?(back|restored|returned|come back|came back)\b|\bthey (have )?brought (the )?light\b|\bup nepa\b", re.IGNORECASE)

_CLAUSE_SPLIT_RE = re.compile(r"[.;!?\n]+|,|\band\b|\bbut\b|\bwhile\b|\balso\b|\bplus\b", re.IGNORECASE)
_LISTING_RE = re.compile(r"\b(i have|i've got|i got|we have|we've got|there is|there's|there are|i cooked|i made|we cooked|i bought|leftover|left over|got)\b", re.IGNORECASE)
_STRIP_LEAD_RE = re.compile(
    r"^\s*(i have|i've got|i got|we have|we've got|there is|there's|there are|i cooked|i made|we cooked|i bought|got|some|a|an|the|my|our|"
    r"(a |one |two |three |half a |big |small )?(pot|plate|bowl|pack|packet|bag|cup|bottle|tray|wrap|piece|pieces|portion|container|flask|jar|tin|can)s? of)\b\s*",
    re.IGNORECASE,
)
_TRAILING_RE = re.compile(r"\s+\b(from|since|at|in|on|that|which|i|we|this|last|yesterday|for|out|left)\b.*$", re.IGNORECASE)
_STOP_CHUNKS = re.compile(r"^(left|kept|put|been|was|were|is|are|has|had|have|still|then|so|cooked|made|bought|it|they|this|that|them|those|these|nothing|no|yes|ok|okay|please|help|what|which|how|when|light|power|generator|gen|lagos)\b", re.IGNORECASE)


def extract_location(text: str) -> str | None:
    lowered = text.lower()
    for city in _KNOWN_CITIES:
        if re.search(rf"(?<![a-z]){re.escape(city)}(?![a-z])", lowered):
            return city.title()
    for match in re.finditer(r"\b(?:in|at|from|around|near)\s+([A-Z][\w'-]+(?:[ -][A-Z][\w'-]+){0,2})", text):
        candidate = match.group(1).strip()
        first = candidate.split()[0].lower()
        if first in _NOT_PLACES or cat.find_foods(candidate):
            continue
        return candidate
    return None


def _clauses(text: str) -> list[tuple[int, int, str]]:
    out: list[tuple[int, int, str]] = []
    pos = 0
    for match in _CLAUSE_SPLIT_RE.finditer(text):
        if match.start() > pos:
            out.append((pos, match.start(), text[pos:match.start()]))
        pos = match.end()
    if pos < len(text):
        out.append((pos, len(text), text[pos:]))
    return [(s, e, c) for s, e, c in out if c.strip()]


def _storage_of(clause: str) -> Storage:
    if _HOT_RE.search(clause):
        return Storage.HOT
    if _FREEZER_RE.search(clause):
        return Storage.FREEZER
    if _FRIDGE_RE.search(clause) and not re.search(r"out of the (fridge|refrigerator)", clause, re.IGNORECASE):
        return Storage.FRIDGE
    if _ROOM_RE.search(clause):
        return Storage.ROOM
    return Storage.UNKNOWN


_RAW_VARIANT = {"cooked_chicken": "raw_chicken", "cooked_meat": "raw_meat", "cooked_fish": "raw_fish"}
_COOKED_VARIANT = {v: k for k, v in _RAW_VARIANT.items()}


def _refine_category(key: str, clause: str) -> tuple[str, FoodState]:
    kind = cat.kind_of(key)
    state = FoodState.UNKNOWN
    if _RAW_RE.search(clause):
        state = FoodState.RAW
    elif _FROZEN_RE.search(clause):
        state = FoodState.FROZEN
    elif _COOKED_RE.search(clause):
        state = FoodState.COOKED
    if kind == cat.COOKED_MEAT_FISH and state in (FoodState.RAW, FoodState.FROZEN):
        key = _RAW_VARIANT.get(key, key)
    elif kind == cat.RAW_MEAT_FISH and state == FoodState.COOKED:
        key = _COOKED_VARIANT.get(key, key)
    if key == "infant_formula" and re.search(r"\b(powder|tin|unopened|dry)\b", clause, re.IGNORECASE):
        key = "formula_powder"
    if key == "milk" and re.search(r"\b(powder|powdered|tin|unopened|uht|carton unopened)\b", clause, re.IGNORECASE):
        key = "shelf_milk"
    if key == "garri_dry" and re.search(r"\b(soaked|soak|wet|with water|drinking)\b", clause, re.IGNORECASE):
        key = cat.UNKNOWN_DEFAULT_KEY
    new_kind = cat.kind_of(key)
    if state == FoodState.UNKNOWN:
        state = {
            cat.RAW_MEAT_FISH: FoodState.RAW, cat.EGG_RAW: FoodState.RAW, cat.DRY_SHELF: FoodState.DRY,
            cat.FORMULA_POWDER: FoodState.DRY, cat.INFANT_FORMULA: FoodState.PREPARED, cat.WHOLE_PRODUCE: FoodState.RAW,
            cat.SHELF_MILK: FoodState.DRY,
        }.get(new_kind, FoodState.COOKED)
    return key, state


def _unknown_name(clause: str) -> str | None:
    chunk = clause.strip()
    for _ in range(3):
        chunk = _STRIP_LEAD_RE.sub("", chunk)
    chunk = _TRAILING_RE.sub("", chunk).strip(" '\"-")
    if not chunk or _STOP_CHUNKS.match(chunk) or re.search(r"\b(it|them|they)\b", clause, re.IGNORECASE):
        return None
    words = chunk.split()
    if not 1 <= len(words) <= 4 or not all(re.fullmatch(r"[A-Za-z'-]+", w) for w in words):
        return None
    return chunk.lower()


def _merge_compounds(foods, clause):
    """Join foods written back to back ("chicken stew", "fish pepper soup") into one dish.

    English puts the dish last, so the merged item takes the last match's key."""
    merged: list[tuple[int, int, str, str]] = []
    for start, end, alias, key in foods:
        if merged and clause[merged[-1][1]:start].strip() == "":
            ps, _pe, palias, _pkey = merged[-1]
            merged[-1] = (ps, end, f"{palias} {alias}", key)
        else:
            merged.append((start, end, alias, key))
    return merged


_SENTENCE_SPLIT_RE = re.compile(r"[.!?\n]+")


def _sentence_storage(sentence: str) -> Storage:
    """Storage for a whole sentence, only when it names exactly one place."""
    kinds = set()
    if _HOT_RE.search(sentence):
        kinds.add(Storage.HOT)
    if _FREEZER_RE.search(sentence):
        kinds.add(Storage.FREEZER)
    if _FRIDGE_RE.search(sentence) and not re.search(r"out of the (fridge|refrigerator)", sentence, re.IGNORECASE):
        kinds.add(Storage.FRIDGE)
    if _ROOM_RE.search(sentence):
        kinds.add(Storage.ROOM)
    return kinds.pop() if len(kinds) == 1 else Storage.UNKNOWN


_MODIFIER_WORDS = re.compile(r"\b(fresh|raw|cooked|frozen|leftover|some|a|an|the|my|our|of|pot|plate|bowl|pack|packet|bag|cup|bottle|tray|container|i|we|have|got|i've|we've|there|is|are|also)\b", re.IGNORECASE)


def _bare_list(sentence: str) -> bool:
    """True when every list entry before the last is just a food ("rice, stew and eggs in the fridge").

    An entry with its own detail ("rice from this morning") means the place at the end may only
    belong to the last item, so the sentence-level place is not spread."""
    parts = [c for _s, _e, c in _clauses(sentence)]
    if len(parts) < 2:
        return False
    for part in parts[:-1]:
        residue = part
        for _s, _e, alias, _k in sorted(cat.find_foods(part), key=lambda m: -len(m[2])):
            residue = re.sub(rf"(?<![a-z]){re.escape(alias)}(?![a-z])", " ", residue, flags=re.IGNORECASE)
        residue = _MODIFIER_WORDS.sub(" ", residue)
        if re.search(r"[A-Za-z0-9]", residue):
            return False
    return True


def parse_message(text: str, now: datetime) -> Situation:
    """Parse one chat message. ``now`` is the user's local time (tz-aware)."""
    situation = Situation()
    if not text or not text.strip():
        return situation
    if _RESET_RE.match(text):
        situation.reset = True
        return situation
    if _POWER_BACK_RE.search(text):
        situation.power_back = True

    situation.location = extract_location(text)
    for label, pattern in _VULNERABLE.items():
        if re.search(pattern, text, re.IGNORECASE):
            situation.vulnerable.append(label)
    if _BACKUP_NO_RE.search(text):
        situation.has_backup_power = False
    elif _BACKUP_YES_RE.search(text):
        situation.has_backup_power = True

    fill = FreezerFill.FULL if _FULL_RE.search(text) else FreezerFill.HALF if _HALF_RE.search(text) else FreezerFill.UNKNOWN
    opened = True if _OPENED_RE.search(text) else False if _CLOSED_RE.search(text) else None

    clauses = _clauses(text)
    items: list[FoodItem] = []
    by_key: dict[str, FoodItem] = {}
    last_item: FoodItem | None = None
    listing_sentence = False

    for _start, _end, clause in clauses:
        is_outage = bool(_OUTAGE_RE.search(clause)) and not _POWER_BACK_RE.search(clause)
        parsed = parse_time(clause, now)
        foods = _merge_compounds(cat.find_foods(clause), clause)
        if _LISTING_RE.search(clause):
            listing_sentence = True
        if is_outage:
            if parsed and situation.outage_start is None:
                situation.outage_start, situation.outage_text, situation.outage_assumed = parsed.when, parsed.text, parsed.assumed
            elif situation.outage_text is None:
                situation.outage_text = "mentioned"
        if not foods:
            if is_outage or _BACKUP_NO_RE.search(clause) or _BACKUP_YES_RE.search(clause):
                continue
            name = _unknown_name(clause) if listing_sentence else None
            if name and not any(re.search(p, clause, re.IGNORECASE) for p in _VULNERABLE.values()) and extract_location(clause) is None:
                key, _uncertain = cat.closest_key(name)
                item = FoodItem(name=name, category=key, uncertain_category=True)
                item.category, item.state = _refine_category(key, clause)
                item.storage = _storage_of(clause)
                if parsed and not is_outage:
                    item.since, item.since_text, item.since_assumed = parsed.when, parsed.text, parsed.assumed
                items.append(item)
                last_item = item
                continue
            # A clause with no food ("left it on the stove since 10am") belongs to the previous item.
            if last_item is not None:
                storage = _storage_of(clause)
                if storage != Storage.UNKNOWN and last_item.storage == Storage.UNKNOWN:
                    last_item.storage = storage
                if parsed and last_item.since is None:
                    last_item.since, last_item.since_text, last_item.since_assumed = parsed.when, parsed.text, parsed.assumed
                if _ICE_YES_RE.search(clause):
                    last_item.ice_crystals = True
                elif _ICE_NO_RE.search(clause):
                    last_item.ice_crystals = False
            continue

        for _s, _e, alias, key in foods:
            refined, state = _refine_category(key, clause)
            item = by_key.get(refined)
            if item is None:
                item = FoodItem(name=alias, category=refined, state=state)
                by_key[refined] = item
                items.append(item)
            storage = _storage_of(clause)
            if storage != Storage.UNKNOWN:
                item.storage = storage
            if parsed and not is_outage and item.since is None:
                item.since, item.since_text, item.since_assumed = parsed.when, parsed.text, parsed.assumed
            if _ICE_YES_RE.search(clause):
                item.ice_crystals = True
            elif _ICE_NO_RE.search(clause):
                item.ice_crystals = False
            if cat.kind_of(item.category) == cat.INFANT_FORMULA and _FEED_STARTED_RE.search(text):
                item.feeding_started = True
            if cat.kind_of(item.category) == cat.EGG_RAW and re.search(r"\b(shelf|basket|crate|counter|not in the fridge|never refrigerated)\b", clause, re.IGNORECASE):
                item.never_refrigerated = True
                item.storage = Storage.ROOM
            last_item = item

    # "I have rice, stew and eggs in the fridge": the place at the end of the list covers every item in it.
    for sentence in _SENTENCE_SPLIT_RE.split(text):
        storage = _sentence_storage(sentence)
        if storage == Storage.UNKNOWN or not _bare_list(sentence):
            continue
        lowered = sentence.lower()
        for item in items:
            if item.storage == Storage.UNKNOWN and re.search(rf"(?<![a-z]){re.escape(item.name.lower())}(?![a-z])", lowered):
                item.storage = storage

    for item in items:
        if item.storage == Storage.FREEZER:
            item.freezer_fill = fill
        if item.storage == Storage.FRIDGE:
            item.fridge_opened = opened
    situation.items = items
    return situation
