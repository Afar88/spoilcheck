"""Deterministic rules engine. Pure Python, no network, no LLM.

Input: a ``Situation`` (parsed food items + outage + eaters), the current
local time, and a ``WeatherContext``. Output: an ``Assessment`` with one
verdict per item, a plan in order, and any follow-up questions.

Every limit comes from ``guidance.py`` (see the source list there). The engine
always leans safe: missing facts never produce a KEEP for perishable food.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from . import catalogue as cat
from . import guidance as g
from .models import Assessment, FoodItem, FoodState, FreezerFill, ItemVerdict, Situation, Storage, Verdict
from .timeparse import fmt_clock, fmt_duration
from .weather import WeatherContext

_TOXIN_NOTE = "re-boiling won't remove toxins some bacteria make while food sits warm"
_RICE_TOXIN_NOTE = "re-heating won't remove the heat-stable toxin Bacillus cereus can make in rice"


def _hours(delta: timedelta) -> float:
    return delta.total_seconds() / 3600.0


def room_limit(kind: str, start: datetime, end: datetime, weather: WeatherContext, vulnerable: bool) -> tuple[float, str, list[str]]:
    """How long this food may sit out, why, and which sources say so."""
    hottest = weather.max_between(start, end)
    limit, why, sources = g.ROOM_TEMP_LIMIT_H, "2-hour limit for food out of the fridge", ["USDA-DZ", "WHO-5K"]
    if hottest > g.HOT_THRESHOLD_C:
        limit, why = g.HOT_ROOM_LIMIT_H, f"1-hour limit because it's above 32 °C ({hottest:.0f} °C)"
    if kind == cat.RICE and limit > g.RICE_LIMIT_H:
        limit, why = g.RICE_LIMIT_H, "cooked rice should be chilled within about 1 hour"
        sources = sources + ["FSA-FACT"]
    if vulnerable and limit > g.VULNERABLE_LIMIT_H:
        limit, why = g.VULNERABLE_LIMIT_H, "stricter 1-hour limit because someone vulnerable is eating"
    return limit, why, sources


def _label(item: FoodItem) -> str:
    return item.name.strip().capitalize() if item.name else cat.spec_for(item.category).label


def _deadline_action(kind: str, item: FoodItem) -> tuple[Verdict, str]:
    """What to do with perishable food that is still inside its window."""
    if kind == cat.RAW_MEAT_FISH or kind == cat.EGG_RAW:
        return Verdict.EAT_NOW, f"cook it right through now (core about {g.REHEAT_C} °C, juices clear)"
    if kind in cat.REBOIL_KINDS:
        return (
            Verdict.RE_BOIL,
            f"bring it to a rolling boil now, then eat it or keep it bubbling hot (above {g.HOT_HOLD_C} °C). Re-boil only once",
        )
    if kind == cat.RICE:
        return Verdict.EAT_NOW, "eat it now; if you reheat it, make it steaming hot, and only once"
    if kind in (cat.COOKED_MEAT_FISH, cat.EGG_COOKED):
        return Verdict.EAT_NOW, f"eat it now, reheated until steaming hot ({g.REHEAT_C} °C / {g.REHEAT_F} °F)"
    if kind == cat.DRINK_PERISHABLE:
        return Verdict.EAT_NOW, "drink it now"
    return Verdict.EAT_NOW, "eat it now"


def _throw_reason(kind: str, base: str) -> str:
    if kind == cat.RICE:
        return f"{base}; {_RICE_TOXIN_NOTE}"
    if kind in (cat.STEW_SOUP, cat.COOKED_DISH, cat.COOKED_MEAT_FISH, cat.SWALLOW):
        return f"{base}; {_TOXIN_NOTE}"
    return base


class _Ctx:
    def __init__(self, situation: Situation, now: datetime, weather: WeatherContext) -> None:
        self.situation = situation
        self.now = now
        self.weather = weather
        self.vulnerable = situation.is_vulnerable


# --- Per-storage evaluators -------------------------------------------------


def _eval_room(item: FoodItem, kind: str, c: _Ctx) -> ItemVerdict:
    label = _label(item)
    if item.since is None:
        q = f"When was the {item.name} cooked or taken out of the fridge?"
        if kind == cat.RAW_MEAT_FISH:
            q = f"How long has the {item.name} been out of the freezer/fridge?"
        verdict = Verdict.THROW_AWAY if c.vulnerable else Verdict.CHECK_FIRST
        reason = "I can't tell how long it's been out, so don't eat it yet"
        if c.vulnerable:
            reason = "I can't tell how long it's been out and someone vulnerable is eating, so the lower-risk choice is to throw it away unless you know the time"
        return ItemVerdict(item=label, category=item.category, verdict=verdict, reason=reason,
                           sources=["USDA-DZ", "WHO-5K"], uncertain=True, question=q, question_field="since")

    limit, why, sources = room_limit(kind, item.since, c.now, c.weather, c.vulnerable)
    elapsed = _hours(c.now - item.since)
    deadline = item.since + timedelta(hours=limit)
    assumptions = [f"took '{item.since_text}' as {fmt_clock(item.since, c.now)}"] if item.since_assumed and item.since_text else []
    if elapsed <= limit:
        verdict, action = _deadline_action(kind, item)
        reason = f"out for {fmt_duration(elapsed)}, inside the {why}: {action}"
        if kind in cat.REBOIL_KINDS:
            sources = sources + ["FSA-COOK"]
        return ItemVerdict(item=label, category=item.category, verdict=verdict, deadline=deadline, reason=reason,
                           sources=sources, assumptions=assumptions, uncertain=item.uncertain_category)
    base = f"out for about {fmt_duration(elapsed)}, past the {why}"
    extra = ["CFS-HK"] + (["FSA-FACT"] if kind == cat.RICE else ["CDC-STAPH"])
    return ItemVerdict(item=label, category=item.category, verdict=Verdict.THROW_AWAY, reason=_throw_reason(kind, base),
                       sources=sources + extra, assumptions=assumptions, uncertain=item.uncertain_category)


def _missing_outage(item: FoodItem, where: str) -> ItemVerdict:
    return ItemVerdict(
        item=_label(item), category=item.category, verdict=Verdict.CHECK_FIRST,
        reason=f"I need to know when the power went off to time the {where}; keep the door shut meanwhile",
        sources=["USDA-EM"], uncertain=True, question="What time did the power go off?", question_field="outage",
    )


def _eval_fridge(item: FoodItem, kind: str, c: _Ctx) -> ItemVerdict:
    label = _label(item)
    if c.situation.has_backup_power:
        return ItemVerdict(item=label, category=item.category, verdict=Verdict.KEEP,
                           reason="your fridge is still powered, so normal storage applies", sources=["FSA-CHILL"])
    outage = c.situation.outage_start
    if outage is None:
        return _missing_outage(item, "fridge")

    # FSA: leftovers within 48 h, rice within 24 h, even when the fridge works.
    if item.since is not None and item.state == FoodState.COOKED:
        max_h = g.RICE_FRIDGE_MAX_H if kind == cat.RICE else g.LEFTOVER_FRIDGE_MAX_H
        if _hours(c.now - item.since) > max_h and kind not in cat.SHELF_STABLE_KINDS:
            return ItemVerdict(item=label, category=item.category, verdict=Verdict.THROW_AWAY,
                               reason=f"cooked more than {int(max_h)} h ago, past the fridge time for leftovers",
                               sources=["FSA-CHILL", "FSA-FACT"])

    if item.fridge_opened:
        cold_until = outage  # door opened: count from the outage itself (lean safe)
        note = ["counted from when the power went off because the door was opened"]
    else:
        cold_until = outage + timedelta(hours=g.FRIDGE_CLOSED_H)
        note = []
    if c.now <= cold_until:
        return ItemVerdict(
            item=label, category=item.category, verdict=Verdict.KEEP, deadline=cold_until,
            reason="a closed fridge keeps food cold for about 4 hours without power; keep the door shut, and if the power isn't back by then, use it or cook it",
            sources=["USDA-EM"], assumptions=note,
        )
    limit, why, sources = room_limit(kind, cold_until, c.now, c.weather, c.vulnerable)
    warm_for = _hours(c.now - cold_until)
    deadline = cold_until + timedelta(hours=limit)
    if warm_for <= limit:
        verdict, action = _deadline_action(kind, item)
        return ItemVerdict(item=label, category=item.category, verdict=verdict, deadline=deadline,
                           reason=f"the fridge has been warming for about {fmt_duration(warm_for)} (past its 4-hour window), still inside the {why}: {action}",
                           sources=["USDA-EM"] + sources, assumptions=note)
    base = f"the fridge has been without power for {fmt_duration(_hours(c.now - outage))}; USDA says to discard perishable food kept in a fridge without power for more than 4 hours"
    return ItemVerdict(item=label, category=item.category, verdict=Verdict.THROW_AWAY, reason=_throw_reason(kind, base),
                       sources=["USDA-EM"] + sources, assumptions=note)


def _eval_freezer(item: FoodItem, kind: str, c: _Ctx) -> ItemVerdict:
    label = _label(item)
    if c.situation.has_backup_power:
        return ItemVerdict(item=label, category=item.category, verdict=Verdict.KEEP,
                           reason="your freezer is still powered, so normal storage applies", sources=["FSA-CHILL"])
    outage = c.situation.outage_start
    if outage is None:
        return _missing_outage(item, "freezer")
    if item.freezer_fill == FreezerFill.FULL:
        hold, fill_txt = g.FREEZER_FULL_H, "a full freezer holds about 48 hours"
    elif item.freezer_fill == FreezerFill.HALF:
        hold, fill_txt = g.FREEZER_HALF_H, "a half-full freezer holds about 24 hours"
    else:
        hold, fill_txt = g.FREEZER_UNKNOWN_H, "assuming half full, a freezer holds about 24 hours (48 if full)"
    assumptions = ["assumed the freezer is half full"] if item.freezer_fill == FreezerFill.UNKNOWN else []
    cold_until = outage + timedelta(hours=hold)
    if c.now <= cold_until:
        return ItemVerdict(item=label, category=item.category, verdict=Verdict.KEEP, deadline=cold_until,
                           reason=f"{fill_txt} with the door shut; keep it closed", sources=["USDA-EM"], assumptions=assumptions)
    if item.ice_crystals:
        return ItemVerdict(item=label, category=item.category, verdict=Verdict.KEEP,
                           reason="it still has ice crystals and feels fridge-cold, so it can be refrozen or cooked now",
                           sources=["USDA-EM"], assumptions=assumptions)
    if item.ice_crystals is None:
        verdict = Verdict.THROW_AWAY if c.vulnerable else Verdict.CHECK_FIRST
        return ItemVerdict(item=label, category=item.category, verdict=verdict,
                           reason=f"past the freezer's window ({fill_txt}); if it has fully thawed and been warm over 2 hours it should go",
                           sources=["USDA-EM"], assumptions=assumptions, uncertain=True,
                           question=f"Does the {item.name} still have ice crystals and feel fridge-cold?", question_field="ice_crystals")
    return ItemVerdict(item=label, category=item.category, verdict=Verdict.THROW_AWAY,
                       reason=f"fully thawed and past the freezer's window ({fill_txt}); thawed food held warm over 2 hours should be discarded",
                       sources=["USDA-EM"], assumptions=assumptions)


def _eval_formula(item: FoodItem, c: _Ctx) -> ItemVerdict:
    label = _label(item)
    if item.feeding_started:
        return ItemVerdict(item=label, category=item.category, verdict=Verdict.THROW_AWAY,
                           reason="leftover formula from a feed must be thrown away; baby's saliva lets bacteria grow",
                           sources=["CDC-PIF", "WHO-PIF"])
    if item.storage == Storage.FRIDGE and not c.situation.has_backup_power and c.situation.outage_start is not None:
        cold_until = c.situation.outage_start + timedelta(hours=g.FRIDGE_CLOSED_H)
        limit_at = cold_until
        if item.since is not None:
            limit_at = min(cold_until, item.since + timedelta(hours=g.FORMULA_FRIDGE_MAX_H))
        if c.now <= limit_at:
            return ItemVerdict(item=label, category=item.category, verdict=Verdict.EAT_NOW, deadline=limit_at,
                               reason="the fridge is still within its 4-hour cold window; use it at the next feed and finish within 1 hour of starting. After this, make each feed fresh",
                               sources=["USDA-EM", "CDC-PIF", "WHO-PIF"])
        return ItemVerdict(item=label, category=item.category, verdict=Verdict.THROW_AWAY,
                           reason="the fridge has been off too long for made-up formula; during power cuts make each feed fresh",
                           sources=["USDA-EM", "CDC-PIF"])
    if item.since is None:
        return ItemVerdict(item=label, category=item.category, verdict=Verdict.THROW_AWAY, uncertain=True,
                           reason="I can't tell when it was made; made-up formula is discarded after 2 hours, so the lower-risk choice is a fresh feed",
                           sources=["WHO-PIF", "CDC-PIF"], question="What time was the formula made up?", question_field="since")
    elapsed = _hours(c.now - item.since)
    deadline = item.since + timedelta(hours=g.FORMULA_PREPARED_LIMIT_H)
    if elapsed <= g.FORMULA_PREPARED_LIMIT_H:
        return ItemVerdict(item=label, category=item.category, verdict=Verdict.EAT_NOW, deadline=deadline,
                           reason=f"made {fmt_duration(elapsed)} ago: feed it before the 2-hour mark and finish within 1 hour of starting; throw away what's left",
                           sources=["WHO-PIF", "CDC-PIF"])
    return ItemVerdict(item=label, category=item.category, verdict=Verdict.THROW_AWAY,
                       reason=f"made {fmt_duration(elapsed)} ago, past the 2-hour limit for made-up formula",
                       sources=["WHO-PIF", "CDC-PIF"])


def _eval_shelf(item: FoodItem, kind: str) -> ItemVerdict:
    reasons = {
        cat.DRY_SHELF: "dry food like bread, tortillas, flour and dry garri doesn't need the fridge; keep it dry and covered (soaked garri or eba is a cooked food)",
        cat.WHOLE_PRODUCE: "whole fruit and raw vegetables don't need the fridge; wash before eating, and once cut, the 2-hour rule applies",
        cat.SHELF_MILK: "powdered or unopened tinned milk is shelf-stable; once mixed or opened, treat it like fresh milk",
        cat.FORMULA_POWDER: "dry formula powder is fine; during power cuts make each feed fresh with water boiled and cooled to no less than 70 °C",
    }
    sources = {cat.DRY_SHELF: ["USDA-EM"], cat.WHOLE_PRODUCE: ["USDA-EM", "WHO-5K"], cat.SHELF_MILK: ["USDA-EM"],
               cat.FORMULA_POWDER: ["CDC-PIF", "WHO-PIF"]}[kind]
    return ItemVerdict(item=_label(item), category=item.category, verdict=Verdict.KEEP, reason=reasons[kind],
                       sources=sources, uncertain=item.uncertain_category)


def _eval_raw_egg(item: FoodItem, c: _Ctx) -> ItemVerdict | None:
    if item.storage in (Storage.ROOM, Storage.UNKNOWN) and (item.never_refrigerated or item.storage == Storage.UNKNOWN):
        return ItemVerdict(item=_label(item), category=item.category, verdict=Verdict.KEEP,
                           reason="shell eggs that were never refrigerated can stay in a cool, dry place; cook them until white and yolk are firm. Eggs that were in a fridge follow the fridge clock",
                           sources=["FSA-FACT"], uncertain=item.storage == Storage.UNKNOWN,
                           assumptions=["assumed the eggs were stored on the shelf, not in the fridge"] if item.storage == Storage.UNKNOWN else [])
    return None


# --- Public API -------------------------------------------------------------


def evaluate_item(item: FoodItem, situation: Situation, now: datetime, weather: WeatherContext) -> ItemVerdict:
    c = _Ctx(situation, now, weather)
    kind = cat.kind_of(item.category)

    if kind in cat.SHELF_STABLE_KINDS:
        return _eval_shelf(item, kind)
    if kind == cat.INFANT_FORMULA:
        return _eval_formula(item, c)
    if kind == cat.EGG_RAW:
        egg = _eval_raw_egg(item, c)
        if egg is not None:
            return egg

    if item.storage == Storage.HOT:
        return ItemVerdict(item=_label(item), category=item.category, verdict=Verdict.KEEP,
                           reason=f"keep it bubbling hot (above {g.HOT_HOLD_C} °C); once it cools, the room-temperature clock starts",
                           sources=["WHO-5K", "USDA-DZ"])
    if item.storage == Storage.ROOM:
        return _eval_room(item, kind, c)
    if item.storage == Storage.FRIDGE:
        return _eval_fridge(item, kind, c)
    if item.storage == Storage.FREEZER:
        return _eval_freezer(item, kind, c)

    # Storage unknown: test the two likely places; if they agree we answer,
    # if not we ask, and give the lower-risk reading meanwhile.
    alt = Storage.FREEZER if (kind == cat.RAW_MEAT_FISH or item.state == FoodState.FROZEN) else Storage.FRIDGE
    room_v = _eval_room(item.model_copy(update={"storage": Storage.ROOM}), kind, c)
    alt_item = item.model_copy(update={"storage": alt})
    alt_v = _eval_freezer(alt_item, kind, c) if alt == Storage.FREEZER else _eval_fridge(alt_item, kind, c)
    if room_v.verdict == alt_v.verdict and room_v.verdict != Verdict.CHECK_FIRST:
        room_v.assumptions.append(f"same answer whether it was out or in the {alt.value}")
        return room_v
    where = "freezer" if alt == Storage.FREEZER else "fridge"
    if room_v.verdict == Verdict.CHECK_FIRST:
        if_room = "I need to know when it was cooked or left out"
    else:
        if_room = room_v.verdict.value + (f" by {fmt_clock(room_v.deadline, now)}" if room_v.deadline else "")
    if_alt = alt_v.verdict.value + (f" until {fmt_clock(alt_v.deadline, now)}" if alt_v.deadline else "")
    verdict = Verdict.THROW_AWAY if (c.vulnerable and Verdict.THROW_AWAY in (room_v.verdict, alt_v.verdict)) else Verdict.CHECK_FIRST
    return ItemVerdict(
        item=_label(item), category=item.category, verdict=verdict, uncertain=True,
        reason=f"if it was out of the fridge: {if_room}; if it was in the {where}: {if_alt}. Don't eat it until we know",
        sources=sorted(set(room_v.sources + alt_v.sources)),
        question=(f"Was the {item.name} in the {where}, or out (on the stove / counter)?"
                  + (" If it was out, when was it cooked?" if room_v.verdict == Verdict.CHECK_FIRST else "")),
        question_field="storage",
    )


_ORDER = {Verdict.THROW_AWAY: 0, Verdict.RE_BOIL: 1, Verdict.EAT_NOW: 1, Verdict.CHECK_FIRST: 2, Verdict.KEEP: 3}


def _plan(verdicts: list[ItemVerdict], situation: Situation, now: datetime) -> list[str]:
    steps: list[str] = []
    bins = [v.item for v in verdicts if v.verdict == Verdict.THROW_AWAY]
    if bins:
        steps.append(f"Throw away: {', '.join(bins)}. Wash your hands and the containers after.")
    urgent = sorted((v for v in verdicts if v.verdict in (Verdict.RE_BOIL, Verdict.EAT_NOW)),
                    key=lambda v: v.deadline or now + timedelta(days=9))
    for v in urgent:
        when = f" before {fmt_clock(v.deadline, now)}" if v.deadline else ""
        if v.verdict == Verdict.RE_BOIL:
            steps.append(f"Re-boil the {v.item.lower()}{when} (rolling boil, stir), then eat it or keep it bubbling hot.")
        elif cat.kind_of(v.category) in (cat.RAW_MEAT_FISH, cat.EGG_RAW):
            steps.append(f"Cook the {v.item.lower()} right through{when}.")
        elif cat.kind_of(v.category) == cat.INFANT_FORMULA:
            steps.append(f"Use the formula for the next feed{when}; throw away whatever is left after the feed.")
        else:
            steps.append(f"Eat the {v.item.lower()}{when}.")
    cold = [v for v in verdicts if v.verdict == Verdict.KEEP and v.deadline]
    if cold:
        first = min(cold, key=lambda v: v.deadline)  # type: ignore[arg-type,return-value]
        steps.append(f"Keep the fridge/freezer shut. If the power isn't back by {fmt_clock(first.deadline, now)}, check in with me again.")  # type: ignore[arg-type]
    if any(v.category == "infant_formula" for v in verdicts) or any(v.category == "formula_powder" for v in verdicts):
        steps.append("While the power is off, make each formula feed fresh with water boiled and cooled to no less than 70 °C.")
    if any(v.verdict == Verdict.CHECK_FIRST for v in verdicts):
        steps.append("Answer the question(s) below and I'll update the plan.")
    return steps


def assess(situation: Situation, now: datetime, weather: WeatherContext) -> Assessment:
    verdicts = []
    for index, item in enumerate(situation.items):
        verdict = evaluate_item(item, situation, now, weather)
        verdict.item_index = index
        verdicts.append(verdict)
    verdicts.sort(key=lambda v: (_ORDER[v.verdict], v.deadline or now + timedelta(days=9)))
    notes: list[str] = []
    if weather.note:
        notes.append(weather.note)
    if situation.outage_assumed and situation.outage_text:
        notes.append(f"I took '{situation.outage_text}' as {fmt_clock(situation.outage_start, now)} for the outage." if situation.outage_start else "")
    if situation.is_vulnerable:
        notes.append(f"Someone vulnerable is eating ({', '.join(situation.vulnerable)}), so I used the stricter limits.")
    if any(v.uncertain and v.category == cat.UNKNOWN_DEFAULT_KEY for v in verdicts) or any(
        i.uncertain_category for i in situation.items
    ):
        notes.append("For food I don't know well I used the closest food type and leaned toward the lower-risk choice.")
    questions: list[str] = []
    for v in verdicts:
        if v.question and v.question not in questions:
            questions.append(v.question)
    temp = weather.current_c if not weather.assumed else None
    return Assessment(
        verdicts=verdicts,
        plan=_plan(verdicts, situation, now),
        questions=questions,
        notes=[n for n in notes if n],
        now=now,
        location_label=weather.location_label or situation.location,
        temp_c=temp,
        temp_assumed=weather.assumed,
    )
