"""Open-model LLM on Nebius Token Factory (OpenAI-compatible API).

The LLM has exactly two jobs and never decides a verdict:
1. ``parse``: turn the chat message into JSON (validated; falls back to the
   regex parser on any problem).
2. ``phrase``: rewrite the engine's verdicts in a warm, short tone. The output
   is rejected (and the template reply is used) unless every item's verdict
   and deadline survive word for word and the word "safe" is not used.

Base URL / model per https://docs.tokenfactory.nebius.com/api-reference/introduction
"""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from . import catalogue as cat
from .config import Settings
from .models import Assessment, FoodItem, FoodState, FreezerFill, Situation, Storage, Verdict
from .timeparse import fmt_clock, parse_time

log = logging.getLogger(__name__)


class _LLMItem(BaseModel):
    name: str
    category: str = "unknown"
    state: str = "unknown"
    storage: str = "unknown"
    time: str | None = None
    ice_crystals: bool | None = None
    feeding_started: bool | None = None
    uncertain: bool = False


class _LLMSituation(BaseModel):
    location: str | None = None
    outage_time: str | None = None
    outage_mentioned: bool = False
    has_backup_power: bool | None = None
    vulnerable: list[str] = Field(default_factory=list)
    freezer_fill: str = "unknown"
    fridge_opened: bool | None = None
    power_back: bool = False
    items: list[_LLMItem] = Field(default_factory=list)


PARSE_SYSTEM = """You extract facts from a cook's message about food during a power cut.
Return ONLY a JSON object, no prose, with keys:
location (city or null), outage_time (the user's words for when power went, e.g. "2pm", "3 hours ago", or null),
outage_mentioned (bool), has_backup_power (true only if a generator/inverter/solar is running the fridge; false if they say no generator; else null),
vulnerable (list from: "baby","young child","pregnant","elderly","sick / weak immunity"),
freezer_fill ("full"|"half"|"unknown"), fridge_opened (bool or null), power_back (bool),
items: list of {name (user's words), category (one of: CATEGORIES), state ("cooked"|"raw"|"frozen"|"dry"|"prepared"|"unknown"),
storage ("room"|"fridge"|"freezer"|"hot"|"unknown"; "hot" only if it is still on the fire/bubbling), time (user's words for when it was
cooked/made/taken out, or null), ice_crystals (bool or null), feeding_started (bool or null, formula only), uncertain (true if you had to guess the category)}.
Never invent a time or a storage place: use null / "unknown" when the user did not say."""

PHRASE_SYSTEM = """You rewrite a food-safety verdict list for a cook in a hot country during a power cut.
Rules: keep EVERY verdict label exactly as given (EAT NOW, RE-BOIL, KEEP, THROW AWAY, CHECK FIRST) and EVERY clock time exactly.
Do not change any verdict, time, or limit. Never use the word "safe"; say "lower risk". Be warm, short, plain English, Markdown.
Keep the plan steps in order and keep the questions. End with: "Lower-risk guidance, not a guarantee. When in doubt, throw it out." """


def _client(settings: Settings):  # type: ignore[no-untyped-def]
    from openai import OpenAI  # imported lazily so tests need no key

    return OpenAI(base_url=settings.nebius_base_url, api_key=settings.nebius_api_key, timeout=20.0, max_retries=1)


def _extract_json(text: str) -> dict[str, Any]:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("no JSON object in LLM output")
    return json.loads(match.group(0))


def _enum(value: str, enum_cls, default):  # type: ignore[no-untyped-def]
    try:
        return enum_cls(value)
    except ValueError:
        return default


def situation_from_llm(data: dict[str, Any], now: datetime) -> Situation:
    """Validate the LLM JSON and resolve its time phrases. Raises on bad JSON."""
    parsed = _LLMSituation.model_validate(data)
    situation = Situation(
        location=parsed.location,
        has_backup_power=parsed.has_backup_power,
        vulnerable=[v for v in parsed.vulnerable if isinstance(v, str)][:5],
        power_back=parsed.power_back,
    )
    if parsed.outage_time:
        t = parse_time(parsed.outage_time, now)
        if t:
            situation.outage_start, situation.outage_text, situation.outage_assumed = t.when, parsed.outage_time, t.assumed
    elif parsed.outage_mentioned:
        situation.outage_text = "mentioned"
    fill = _enum(parsed.freezer_fill, FreezerFill, FreezerFill.UNKNOWN)
    for raw in parsed.items[:20]:
        key, uncertain = (raw.category, raw.uncertain) if raw.category in cat.CATALOGUE else cat.closest_key(raw.name)
        item = FoodItem(
            name=raw.name[:60],
            category=key,
            state=_enum(raw.state, FoodState, FoodState.UNKNOWN),
            storage=_enum(raw.storage, Storage, Storage.UNKNOWN),
            ice_crystals=raw.ice_crystals,
            feeding_started=raw.feeding_started,
            uncertain_category=uncertain or raw.uncertain,
        )
        if raw.time:
            t = parse_time(raw.time, now)
            if t:
                item.since, item.since_text, item.since_assumed = t.when, raw.time, t.assumed
        if item.storage == Storage.FREEZER:
            item.freezer_fill = fill
        if item.storage == Storage.FRIDGE:
            item.fridge_opened = parsed.fridge_opened
        situation.items.append(item)
    return situation


def parse(text: str, now: datetime, settings: Settings) -> Situation | None:
    """LLM parse; returns None on any failure so the caller can fall back."""
    if not settings.llm_enabled:
        return None
    try:
        system = PARSE_SYSTEM.replace("CATEGORIES", ", ".join(sorted(cat.CATALOGUE)))
        resp = _client(settings).chat.completions.create(
            model=settings.nebius_model,
            temperature=0,
            max_tokens=900,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": text[:2000]}],
        )
        return situation_from_llm(_extract_json(resp.choices[0].message.content or ""), now)
    except (ValidationError, ValueError, KeyError, TypeError) as exc:
        log.warning("LLM parse rejected: %s", exc)
        return None
    except Exception as exc:  # network / auth / rate limit: never crash the chat
        log.warning("LLM parse failed: %s", exc)
        return None


def phrasing_is_faithful(text: str, a: Assessment) -> bool:
    """True if every verdict label and deadline survived and 'safe' is not claimed."""
    if re.search(r"\bsafe\b", text, re.IGNORECASE):
        return False
    upper = text.upper()
    for v in a.verdicts:
        if v.verdict.value not in upper:
            return False
        if v.deadline is not None and fmt_clock(v.deadline, a.now) not in text:
            return False
    return True


def phrase(a: Assessment, template_reply: str, settings: Settings) -> str | None:
    if not (settings.llm_enabled and settings.use_llm_phrasing) or not a.verdicts:
        return None
    try:
        resp = _client(settings).chat.completions.create(
            model=settings.nebius_model,
            temperature=0.3,
            max_tokens=900,
            messages=[{"role": "system", "content": PHRASE_SYSTEM}, {"role": "user", "content": template_reply}],
        )
        text = (resp.choices[0].message.content or "").strip()
        return text if text and phrasing_is_faithful(text, a) else None
    except Exception as exc:  # never crash the chat
        log.warning("LLM phrasing failed: %s", exc)
        return None


__all__ = ["parse", "phrase", "phrasing_is_faithful", "situation_from_llm", "Verdict"]
