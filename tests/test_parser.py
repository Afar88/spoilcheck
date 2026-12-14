from __future__ import annotations

from datetime import timedelta

from spoilcheck.catalogue import closest_key, kind_of
from spoilcheck.models import FreezerFill, Storage
from spoilcheck.parser import extract_location, parse_message
from spoilcheck.timeparse import fmt_clock, parse_time

from .conftest import NOW


def test_demo_message_lagos():
    s = parse_message(
        "Power went off at 2pm in Lagos. I have a pot of stew, rice from this morning and raw chicken in the freezer. No generator.",
        NOW,
    )
    assert s.location == "Lagos"
    assert s.outage_start == NOW.replace(hour=14, minute=0)
    assert s.has_backup_power is False
    cats = {i.category: i for i in s.items}
    assert set(cats) == {"tomato_stew", "rice", "raw_chicken"}
    assert cats["raw_chicken"].storage == Storage.FREEZER
    assert cats["rice"].since_assumed and cats["rice"].since is not None


def test_nepa_slang_and_relative_time():
    s = parse_message("NEPA took light 3 hours ago in Ibadan. Egusi soup in the fridge.", NOW)
    assert s.outage_start == NOW - timedelta(hours=3)
    assert s.items[0].category == "egusi" and s.items[0].storage == Storage.FRIDGE


def test_vulnerable_and_formula():
    s = parse_message("My baby's formula was made at 4pm. Power is off since 1pm.", NOW)
    assert "baby" in s.vulnerable
    assert s.items[0].category == "infant_formula"
    assert s.items[0].since == NOW.replace(hour=16, minute=0)


def test_dry_garri_vs_eba():
    s = parse_message("I have garri and eba from lunch", NOW)
    kinds = {i.category: kind_of(i.category) for i in s.items}
    assert kinds["garri_dry"] == "dry_shelf"
    assert kinds["eba"] == "swallow"


def test_orphan_clause_attaches_to_previous_food():
    s = parse_message("I cooked beans at 9am and left it on the stove", NOW)
    beans = s.items[0]
    assert beans.storage == Storage.ROOM and beans.since == NOW.replace(hour=9, minute=0)


def test_unknown_food_is_flagged():
    s = parse_message("I have some kelewele from this afternoon", NOW)
    assert s.items and s.items[0].name == "kelewele" and s.items[0].uncertain_category


def test_closest_key_hints():
    assert closest_key("mushroom risotto") == ("rice", True)
    assert closest_key("chicken stew")[0] == "tomato_stew"
    assert closest_key("xyzzy") == ("cooked_dish_unknown", True)


def test_freezer_fill_and_ice():
    s = parse_message("Chicken in the freezer, freezer is full, still has ice crystals. Light went yesterday 6pm", NOW)
    chicken = s.items[0]
    assert chicken.freezer_fill == FreezerFill.FULL and chicken.ice_crystals is True


def test_nonsense_input_gives_nothing():
    s = parse_message("asdfgh qwerty !!!", NOW)
    assert s.items == []


def test_reset_and_power_back():
    assert parse_message("reset", NOW).reset
    assert parse_message("The light is back!", NOW).power_back


def test_location_capitalised_unknown_city():
    assert extract_location("I'm in Ouagadougou now") == "Ouagadougou"
    assert extract_location("Lagos") == "Lagos"


def test_time_parsing_variants():
    assert parse_time("at 14:30", NOW).when == NOW.replace(hour=14, minute=30)
    assert parse_time("since 2 hours", NOW).when == NOW - timedelta(hours=2)
    # 9pm said at 17:30 means yesterday 21:00
    assert parse_time("at 9pm", NOW).when == (NOW - timedelta(days=1)).replace(hour=21, minute=0)
    assert parse_time("last night", NOW).assumed
    assert fmt_clock(NOW + timedelta(days=1), NOW).startswith("tomorrow")


def test_place_at_end_of_bare_list_covers_every_item():
    s = parse_message("Power went off at 9pm last night in Lagos. I have jollof rice, chicken stew, fresh milk and eggs in the fridge.", NOW)
    assert [i.name for i in s.items] == ["jollof rice", "chicken stew", "fresh milk", "eggs"]
    assert all(i.storage == Storage.FRIDGE for i in s.items)


def test_place_not_spread_when_entries_have_own_detail():
    s = parse_message("I have a pot of stew, rice from this morning and raw chicken in the freezer.", NOW)
    by = {i.name: i for i in s.items}
    assert by["raw chicken"].storage == Storage.FREEZER if "raw chicken" in by else True
    assert by["stew"].storage == Storage.UNKNOWN
