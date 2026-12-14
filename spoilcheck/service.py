"""Conversation logic, independent of uAgents so it can be tested directly.

``handle_message`` takes the user's text plus the stored session for that
sender and returns the reply text, an optional ASI:One card, and the new
session to store. It never raises: any unexpected error becomes a friendly
message.
"""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable
from zoneinfo import ZoneInfo

from . import cards, llm
from . import parser as fallback_parser
from .config import Settings, load_settings
from .formatter import DISCLAIMER, HELP_TEXT, format_assessment
from .models import Assessment, FoodItem, ItemVerdict, Situation, Storage, Verdict
from .rules import assess
from .timeparse import parse_time
from .weather import WeatherContext, get_weather

log = logging.getLogger(__name__)

WeatherFn = Callable[[str | None, str], WeatherContext]
NowFn = Callable[[ZoneInfo], datetime]

_ALL_RE = re.compile(r"\b(all|both|everything|every one|all of them)\b", re.IGNORECASE)
_YES_RE = re.compile(r"^\s*(yes|yeah|yep|still icy|still has ice|it does)\b", re.IGNORECASE)
_NO_RE = re.compile(r"^\s*(no|nope|fully thawed|it's thawed|thawed)\b", re.IGNORECASE)
_DONT_KNOW_RE = re.compile(r"\b(i don'?t know|not sure|no idea|can'?t remember|cannot remember|dunno)\b", re.IGNORECASE)


@dataclass
class Reply:
    text: str
    card: dict[str, str] | None
    session: str | None  # JSON to store; None means clear
    end_session: bool = False


def _default_now(tz: ZoneInfo) -> datetime:
    return datetime.now(tz)


def _load(session_json: str | None) -> tuple[Situation, list[dict[str, Any]]]:
    if not session_json:
        return Situation(), []
    try:
        data = json.loads(session_json)
        return Situation.model_validate(data.get("situation", {})), list(data.get("pending", []))
    except (ValueError, TypeError) as exc:
        log.warning("bad session, starting fresh: %s", exc)
        return Situation(), []


def _dump(situation: Situation, a: Assessment | None) -> str:
    pending = []
    if a is not None:
        pending = [{"index": v.item_index, "field": v.question_field} for v in a.verdicts if v.question_field]
    return json.dumps({"situation": json.loads(situation.model_dump_json()), "pending": pending})


def _same(a: FoodItem, b: FoodItem) -> bool:
    return a.category == b.category or a.name.lower() == b.name.lower()


def merge(old: Situation, new: Situation) -> Situation:
    """Fold a follow-up message into what we already know."""
    merged = old.model_copy(deep=True)
    merged.location = new.location or old.location
    if new.outage_start is not None:
        merged.outage_start, merged.outage_text, merged.outage_assumed = new.outage_start, new.outage_text, new.outage_assumed
    if new.has_backup_power is not None:
        merged.has_backup_power = new.has_backup_power
    merged.vulnerable = list(dict.fromkeys(old.vulnerable + new.vulnerable))
    for item in new.items:
        match = next((o for o in merged.items if _same(o, item)), None)
        if match is None:
            merged.items.append(item)
            continue
        for field in ("storage", "since", "since_text", "since_assumed", "freezer_fill", "fridge_opened", "ice_crystals",
                      "feeding_started", "never_refrigerated"):
            value = getattr(item, field)
            default = FoodItem.model_fields[field].default
            if value is not None and value != default:
                setattr(match, field, value)
    return merged


def _apply_bare_answer(situation: Situation, pending: list[dict[str, Any]], text: str, now: datetime) -> bool:
    """'It was in the fridge' / '10am' / 'yes' answering our last question."""
    if not pending:
        return False
    changed = False
    storage = fallback_parser._storage_of(text)
    if storage == Storage.UNKNOWN and re.search(r"\b(out|outside|on the stove|counter)\b", text, re.IGNORECASE):
        storage = Storage.ROOM
    when = parse_time(text, now)
    targets = [p for p in pending if p.get("index") is not None and p["index"] < len(situation.items)]
    storage_targets = [p for p in targets if p["field"] == "storage"]
    if storage != Storage.UNKNOWN and storage_targets:
        chosen = storage_targets if (_ALL_RE.search(text) or len(storage_targets) == 1) else storage_targets[:1]
        for p in chosen:
            situation.items[p["index"]].storage = storage
            changed = True
    if when is not None:
        time_targets = [p for p in targets if p["field"] in ("since", "storage") and situation.items[p["index"]].since is None]
        outage_pending = any(p["field"] == "outage" for p in pending)
        if outage_pending and situation.outage_start is None and not time_targets:
            situation.outage_start, situation.outage_text, situation.outage_assumed = when.when, when.text, when.assumed
            changed = True
        elif time_targets:
            item = situation.items[time_targets[0]["index"]]
            item.since, item.since_text, item.since_assumed = when.when, when.text, when.assumed
            changed = True
        elif outage_pending and situation.outage_start is None:
            situation.outage_start, situation.outage_text, situation.outage_assumed = when.when, when.text, when.assumed
            changed = True
    ice_targets = [p for p in targets if p["field"] == "ice_crystals"]
    if ice_targets and (_YES_RE.search(text) or _NO_RE.search(text)):
        value = bool(_YES_RE.search(text))
        for p in ice_targets:
            situation.items[p["index"]].ice_crystals = value
        changed = True
    return changed


def _apply_card_answer(situation: Situation, selection: dict[str, Any], now: datetime) -> None:
    for key, value in selection.items():
        if not isinstance(value, str) or not value.strip():
            continue
        if key == "outage":
            t = parse_time(value, now)
            if t:
                situation.outage_start, situation.outage_text, situation.outage_assumed = t.when, value, False
            continue
        m = re.fullmatch(r"q(\d+)_(storage|since|ice)", key)
        if not m or int(m.group(1)) >= len(situation.items):
            continue
        item = situation.items[int(m.group(1))]
        field = m.group(2)
        if field == "storage":
            try:
                item.storage = Storage(value)
            except ValueError:
                pass
        elif field == "since":
            t = parse_time(value, now)
            if t:
                item.since, item.since_text, item.since_assumed = t.when, value, False
        elif field == "ice":
            item.ice_crystals = value.lower().startswith("y")


def _lean_safe(a: Assessment) -> None:
    """User doesn't know a missing fact: unresolved items become THROW AWAY."""
    for v in a.verdicts:
        if v.verdict == Verdict.CHECK_FIRST:
            v.verdict = Verdict.THROW_AWAY
            v.reason = "you're not sure of the missing detail, so the lower-risk choice is to throw it away"
            v.question = None
            v.question_field = None
            v.deadline = None
    a.questions = []
    bins = [v.item for v in a.verdicts if v.verdict == Verdict.THROW_AWAY]
    a.plan = [s for s in a.plan if not s.startswith(("Throw away:", "Answer the question"))]
    if bins:
        a.plan.insert(0, f"Throw away: {', '.join(bins)}. Wash your hands and the containers after.")


POWER_BACK_TEXT = (
    "Good news that the power is back.\n\n"
    "- Anything I marked **KEEP** that was still inside its deadline can stay in the fridge or freezer.\n"
    "- Frozen food that still has ice crystals and feels fridge-cold can be refrozen; fully thawed food that was warm "
    "for over 2 hours should go (USDA FSIS).\n"
    "- Food I marked **THROW AWAY** stays thrown away: chilling it again doesn't undo the time it spent warm.\n"
    "- Leftovers you put back: eat within 2 days, rice within 1 day (UK FSA), and reheat only once.\n\n"
    "Message me again next time the power goes."
)


class Spoilcheck:
    """Stateless service; session state is passed in and returned."""

    def __init__(self, settings: Settings | None = None, weather_fn: WeatherFn | None = None, now_fn: NowFn | None = None) -> None:
        self.settings = settings or load_settings()
        self.weather_fn: WeatherFn = weather_fn or (lambda loc, tz: get_weather(loc, tz))
        self.now_fn: NowFn = now_fn or _default_now

    def handle_message(self, text: str, session_json: str | None = None) -> Reply:
        try:
            return self._handle(text or "", session_json)
        except Exception as exc:  # last line of defence: never crash the agent
            log.exception("unexpected error: %s", exc)
            return Reply(
                text="Sorry, something went wrong on my side. Please send the food list again, for example: "
                "\"Power went off at 2pm in Lagos. Stew on the stove since 10am, rice in the fridge.\"",
                card=None, session=session_json,
            )

    def _handle(self, text: str, session_json: str | None) -> Reply:
        old, pending = _load(session_json)
        selection = self._selection(text)
        action = selection.get("action") if selection else None
        if action == "reset":
            return Reply(text="Cleared. Tell me what food you have and when the power went off.", card=None, session=None)
        if action == "power_back":
            return Reply(text=POWER_BACK_TEXT, card=None, session=None, end_session=True)

        location = old.location
        if not selection:
            location = fallback_parser.extract_location(text) or location
        weather = self.weather_fn(location, self.settings.default_timezone)
        now = self.now_fn(weather.timezone)
        lean_safe = action == "dont_know"

        if selection:
            situation = old.model_copy(deep=True)
            if action == "answer":
                _apply_card_answer(situation, selection, now)
        else:
            new = llm.parse(text, now, self.settings) or fallback_parser.parse_message(text, now)
            if new.location and not location:
                # The LLM found a place the regex missed: re-time everything in that zone.
                weather = self.weather_fn(new.location, self.settings.default_timezone)
                now = self.now_fn(weather.timezone)
                new = llm.parse(text, now, self.settings) or fallback_parser.parse_message(text, now)
            if new.reset:
                return Reply(text="Cleared. Tell me what food you have and when the power went off.", card=None, session=None)
            if new.power_back and not new.items:
                return Reply(text=POWER_BACK_TEXT, card=None, session=None, end_session=True)
            if new.outage_text is not None and len(new.items) >= 2:
                # A full new story (outage + a food list) starts a new check instead of piling onto the last one.
                situation = new.model_copy(deep=True)
                situation.location = new.location or location
            else:
                situation = merge(old, new)
            if not new.items:
                _apply_bare_answer(situation, pending, text, now)
                if pending and _DONT_KNOW_RE.search(text):
                    lean_safe = True

        if not situation.items:
            return Reply(text=HELP_TEXT, card=None, session=_dump(situation, None) if situation.location or situation.outage_start else None)

        a = assess(situation, now, weather)
        if lean_safe:
            _lean_safe(a)
        if situation.location is None and not any("city" in q for q in a.questions):
            a.notes.append("Tell me your city and I'll use the live temperature there.")
        template = format_assessment(a)
        reply_text = llm.phrase(a, template, self.settings) or template
        card = cards.card_for(a) if self.settings.cards_enabled else None
        return Reply(text=reply_text, card=card, session=_dump(situation, a))

    @staticmethod
    def _selection(text: str) -> dict[str, Any] | None:
        """Card clicks arrive as a JSON object when the user @mentions us."""
        stripped = text.strip()
        if not (stripped.startswith("{") and stripped.endswith("}")):
            return None
        try:
            data = json.loads(stripped)
        except ValueError:
            return None
        return data if isinstance(data, dict) and "action" in data else None


__all__ = ["Spoilcheck", "Reply", "merge", "DISCLAIMER", "ItemVerdict"]
