"""Rules engine scenarios. Each test names the guidance line it checks."""

from __future__ import annotations

from datetime import timedelta

import pytest

from spoilcheck.models import FoodItem, FoodState, FreezerFill, Situation, Storage, Verdict
from spoilcheck.rules import assess, evaluate_item, room_limit

from .conftest import NOW, weather_at


def item(category: str, storage: Storage = Storage.ROOM, hours_ago: float | None = None, **kw) -> FoodItem:
    since = NOW - timedelta(hours=hours_ago) if hours_ago is not None else None
    state = kw.pop("state", FoodState.COOKED)
    return FoodItem(name=kw.pop("name", category.replace("_", " ")), category=category, storage=storage, since=since, state=state, **kw)


def judge(food: FoodItem, weather=None, outage_hours_ago: float | None = None, **sit) -> object:
    outage = NOW - timedelta(hours=outage_hours_ago) if outage_hours_ago is not None else None
    s = Situation(items=[food], outage_start=outage, **sit)
    return evaluate_item(food, s, NOW, weather or weather_at(28.0))


# --- Room temperature: USDA 2 h / 1 h above 90 F, WHO 2 h ------------------

def test_stew_within_two_hours_mild_is_reboil():
    v = judge(item("tomato_stew", hours_ago=1.5))
    assert v.verdict == Verdict.RE_BOIL
    assert v.deadline == NOW + timedelta(minutes=30)


def test_stew_over_two_hours_is_throw_away_even_if_reboiled():
    v = judge(item("egusi", hours_ago=3))
    assert v.verdict == Verdict.THROW_AWAY
    assert "re-boiling won't remove toxins" in v.reason


def test_hot_weather_uses_one_hour_limit():
    v = judge(item("okra", hours_ago=1.5), weather=weather_at(35.0))
    assert v.verdict == Verdict.THROW_AWAY
    assert "1-hour" in v.reason


def test_room_limit_threshold_is_32_2c():
    assert room_limit("stew_soup", NOW - timedelta(hours=1), NOW, weather_at(32.0), False)[0] == 2.0
    assert room_limit("stew_soup", NOW - timedelta(hours=1), NOW, weather_at(32.5), False)[0] == 1.0


def test_weather_fallback_assumes_hot():
    v = judge(item("beans", hours_ago=1.5), weather=weather_at(20.0, assumed=True))
    assert v.verdict == Verdict.THROW_AWAY


# --- Rice: FSA chill within ~1 h; B. cereus toxin is heat-stable -----------

def test_rice_within_one_hour_is_eat_now():
    v = judge(item("jollof", hours_ago=0.5))
    assert v.verdict == Verdict.EAT_NOW


def test_rice_after_ninety_minutes_is_throw_away_not_reboil():
    v = judge(item("fried_rice", hours_ago=1.5))
    assert v.verdict == Verdict.THROW_AWAY
    assert "Bacillus cereus" in v.reason


def test_rice_never_gets_reboil_verdict():
    for hours in (0.1, 0.5, 0.9):
        assert judge(item("rice", hours_ago=hours)).verdict != Verdict.RE_BOIL


# --- Vulnerable eaters: stricter of the official limits --------------------

def test_vulnerable_eater_tightens_to_one_hour():
    food = item("pepper_soup", hours_ago=1.5)
    assert judge(food).verdict == Verdict.RE_BOIL
    assert judge(food, vulnerable=["pregnant"]).verdict == Verdict.THROW_AWAY


def test_vulnerable_unknown_time_leans_to_throw_away():
    v = judge(item("moi_moi"), vulnerable=["elderly"])
    assert v.verdict == Verdict.THROW_AWAY
    assert v.question


def test_unknown_time_asks_instead_of_guessing():
    v = judge(item("beans"))
    assert v.verdict == Verdict.CHECK_FIRST
    assert v.question_field == "since"


# --- Infant formula: WHO discard after 2 h; CDC 1 h from start of feed ----

def test_formula_inside_two_hours_feed_now():
    v = judge(item("infant_formula", hours_ago=1.0, state=FoodState.PREPARED), vulnerable=["baby"])
    assert v.verdict == Verdict.EAT_NOW
    assert v.deadline == NOW + timedelta(hours=1)


def test_formula_after_two_hours_throw_away():
    v = judge(item("infant_formula", hours_ago=2.5, state=FoodState.PREPARED))
    assert v.verdict == Verdict.THROW_AWAY


def test_formula_leftover_after_feed_throw_away():
    v = judge(item("infant_formula", hours_ago=0.2, state=FoodState.PREPARED, feeding_started=True))
    assert v.verdict == Verdict.THROW_AWAY


def test_formula_unknown_time_throw_away():
    assert judge(item("infant_formula", state=FoodState.PREPARED)).verdict == Verdict.THROW_AWAY


def test_formula_powder_keep():
    assert judge(item("formula_powder", state=FoodState.DRY)).verdict == Verdict.KEEP


# --- Fridge: USDA ~4 h closed ----------------------------------------------

def test_fridge_within_four_hours_keep_with_deadline():
    v = judge(item("yoghurt", Storage.FRIDGE), outage_hours_ago=3)
    assert v.verdict == Verdict.KEEP
    assert v.deadline == NOW + timedelta(hours=1)


def test_fridge_past_four_hours_then_short_window_eat_now():
    v = judge(item("tomato_stew", Storage.FRIDGE), outage_hours_ago=5)
    assert v.verdict == Verdict.RE_BOIL  # warming 1 h, inside the 2 h window


def test_fridge_long_outage_throw_away():
    assert judge(item("milk", Storage.FRIDGE), outage_hours_ago=9).verdict == Verdict.THROW_AWAY


def test_fridge_opened_counts_from_outage():
    v = judge(item("cooked_meat", Storage.FRIDGE, fridge_opened=True), outage_hours_ago=3)
    assert v.verdict == Verdict.THROW_AWAY


def test_fridge_without_outage_time_asks():
    v = judge(item("cooked_chicken", Storage.FRIDGE))
    assert v.verdict == Verdict.CHECK_FIRST and v.question_field == "outage"


def test_backup_power_keeps_fridge_food():
    assert judge(item("milk", Storage.FRIDGE), outage_hours_ago=10, has_backup_power=True).verdict == Verdict.KEEP


def test_rice_in_fridge_older_than_a_day_throw_away():
    assert judge(item("rice", Storage.FRIDGE, hours_ago=30), outage_hours_ago=1).verdict == Verdict.THROW_AWAY


# --- Freezer: USDA 48 h full / 24 h half; ice crystals -> refreeze --------

def test_half_freezer_keep_until_24h():
    v = judge(item("raw_chicken", Storage.FREEZER, state=FoodState.RAW), outage_hours_ago=3)
    assert v.verdict == Verdict.KEEP
    assert v.deadline == NOW + timedelta(hours=21)


def test_full_freezer_holds_48h():
    v = judge(item("raw_fish", Storage.FREEZER, state=FoodState.RAW, freezer_fill=FreezerFill.FULL), outage_hours_ago=30)
    assert v.verdict == Verdict.KEEP


def test_freezer_past_window_with_ice_crystals_keep():
    v = judge(item("raw_meat", Storage.FREEZER, state=FoodState.RAW, ice_crystals=True), outage_hours_ago=30)
    assert v.verdict == Verdict.KEEP


def test_freezer_past_window_thawed_throw_away():
    v = judge(item("raw_meat", Storage.FREEZER, state=FoodState.RAW, ice_crystals=False), outage_hours_ago=30)
    assert v.verdict == Verdict.THROW_AWAY


def test_freezer_past_window_unknown_asks_about_ice():
    v = judge(item("raw_chicken", Storage.FREEZER, state=FoodState.RAW), outage_hours_ago=30)
    assert v.verdict == Verdict.CHECK_FIRST and v.question_field == "ice_crystals"


# --- Shelf-stable and other classes ----------------------------------------

@pytest.mark.parametrize("category", ["garri_dry", "bread", "tortillas", "whole_produce", "shelf_milk"])
def test_shelf_stable_keep(category):
    assert judge(item(category, hours_ago=20, state=FoodState.DRY)).verdict == Verdict.KEEP


def test_cut_fruit_follows_two_hour_rule():
    assert judge(item("cut_fruit", hours_ago=3, state=FoodState.RAW)).verdict == Verdict.THROW_AWAY


def test_raw_meat_on_counter_within_window_cook_now():
    v = judge(item("raw_chicken", Storage.ROOM, hours_ago=0.5, state=FoodState.RAW))
    assert v.verdict == Verdict.EAT_NOW and "cook" in v.reason


def test_hot_holding_keep():
    assert judge(item("ogbono", Storage.HOT, hours_ago=8)).verdict == Verdict.KEEP


def test_unknown_storage_disagreeing_scenarios_asks():
    v = judge(item("rice", Storage.UNKNOWN, hours_ago=8), outage_hours_ago=2)
    assert v.verdict == Verdict.CHECK_FIRST and v.question_field == "storage"


def test_unknown_storage_agreeing_scenarios_answers():
    # Out 8 h -> throw; fridge off 10 h -> throw. Same answer, no question.
    v = judge(item("tomato_stew", Storage.UNKNOWN, hours_ago=8), outage_hours_ago=10)
    assert v.verdict == Verdict.THROW_AWAY and v.question is None


def test_assessment_orders_throw_first_and_builds_plan(mild):
    s = Situation(
        items=[item("raw_chicken", Storage.FREEZER, state=FoodState.RAW), item("rice", hours_ago=5), item("tomato_stew", hours_ago=1)],
        outage_start=NOW - timedelta(hours=3),
    )
    a = assess(s, NOW, mild)
    assert [v.verdict for v in a.verdicts] == [Verdict.THROW_AWAY, Verdict.RE_BOIL, Verdict.KEEP]
    assert a.plan[0].startswith("Throw away")


def test_engine_never_says_safe(mild):
    s = Situation(items=[item("tomato_stew", hours_ago=1), item("bread", state=FoodState.DRY)], outage_start=NOW)
    a = assess(s, NOW, mild)
    text = " ".join(v.reason for v in a.verdicts) + " ".join(a.plan)
    assert " safe " not in f" {text.lower()} "
