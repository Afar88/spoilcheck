"""Chat handler tests: session memory, follow-ups, cards, robustness."""

from __future__ import annotations

import json

from spoilcheck.cards import MAX_DEPTH, depth
from spoilcheck.llm import phrasing_is_faithful, situation_from_llm
from spoilcheck.service import Spoilcheck

from .conftest import NOW, weather_at

DEMO = "Power went off at 2pm in Lagos. I have a pot of stew, rice from this morning and raw chicken in the freezer. No generator."


def bot(settings, temp: float = 28.0, assumed: bool = False) -> Spoilcheck:
    return Spoilcheck(settings, weather_fn=lambda loc, tz: weather_at(temp, assumed), now_fn=lambda tz: NOW)


def test_demo_asks_followup_with_form_card(settings):
    r = bot(settings).handle_message(DEMO)
    assert "CHECK FIRST" in r.text and "KEEP until tomorrow 14:00" in r.text
    assert r.card and r.card["card_protocol_version"] == "1" and r.card["card_kind"] == "custom"
    payload = json.loads(r.card["card_payload"])
    assert payload["root"]["title"] == "A few quick answers"
    assert depth(payload["root"]) <= MAX_DEPTH


def test_followup_text_uses_session(settings):
    b = bot(settings)
    first = b.handle_message(DEMO)
    second = b.handle_message("The stew was on the stove since 10am and the rice was in the fridge", first.session)
    assert "THROW AWAY" in second.text  # stew out 7.5 h
    assert "KEEP until 18:00" in second.text  # rice in fridge
    assert "Your food plan" in json.loads(second.card["card_payload"])["root"]["title"]


def test_bare_answer_fills_pending_question(settings):
    b = bot(settings)
    first = b.handle_message("Stew in the fridge. I'm in Lagos.")
    assert "What time did the power go off?" in first.text
    second = b.handle_message("3pm", first.session)
    assert "KEEP until 19:00" in second.text


def test_card_selection_json_answers(settings):
    b = bot(settings)
    first = b.handle_message(DEMO)
    selection = json.dumps({"action": "answer", "q0_storage": "fridge", "q1_storage": "room"})
    second = b.handle_message(selection, first.session)
    assert "THROW AWAY" in second.text  # rice out since morning
    assert second.text.count("KEEP") >= 2


def test_dont_know_leans_safe(settings):
    b = bot(settings)
    first = b.handle_message(DEMO)
    second = b.handle_message(json.dumps({"action": "dont_know"}), first.session)
    assert "CHECK FIRST" not in second.text
    assert second.text.count("THROW AWAY") >= 2


def test_power_back_and_reset_clear_session(settings):
    b = bot(settings)
    first = b.handle_message(DEMO)
    assert b.handle_message('{"action": "power_back"}', first.session).session is None
    assert b.handle_message("reset", first.session).session is None


def test_nonsense_gets_help_not_crash(settings):
    r = bot(settings).handle_message("???")
    assert "Spoilcheck" in r.text and "Power's out. What can you still eat?" in r.text


def test_empty_and_garbage_session_never_crash(settings):
    b = bot(settings)
    assert b.handle_message("", None).text
    assert "Spoilcheck" in b.handle_message("Rice at 1pm on the counter in Lagos", "{not json").text


def test_weather_fallback_note_in_reply(settings):
    r = bot(settings, assumed=True).handle_message("Okra soup cooked 90 minutes ago, on the counter, Lagos")
    assert "assuming 32 °C+" in r.text and "THROW AWAY" in r.text


def test_reply_contains_disclaimer_and_never_claims_safe(settings):
    r = bot(settings).handle_message("Jollof rice cooked 30 minutes ago on the table in Lagos")
    assert "not a guarantee" in r.text
    assert " safe " not in f" {r.text.lower()} "


def test_llm_json_validation_and_faithfulness_guard(settings):
    data = {
        "location": "Lagos", "outage_time": "2pm", "has_backup_power": False, "vulnerable": ["baby"],
        "items": [{"name": "egusi", "category": "egusi", "storage": "room", "time": "noon"},
                  {"name": "kenkey with shito", "category": "not-a-key"}],
    }
    s = situation_from_llm(data, NOW)
    assert s.outage_start == NOW.replace(hour=14, minute=0)
    assert s.items[1].category in ("pounded_yam", "sauce")  # mapped by closest_key
    b = bot(settings)
    r = b.handle_message("Egusi on the counter since noon in Lagos")
    from spoilcheck.parser import parse_message
    from spoilcheck.rules import assess
    a = assess(parse_message("Egusi on the counter since noon in Lagos", NOW), NOW, weather_at(28))
    assert phrasing_is_faithful(r.text, a)
    assert not phrasing_is_faithful("All good, it's safe to eat!", a)


def test_new_full_story_starts_fresh(settings):
    b = bot(settings)
    first = b.handle_message(DEMO)
    second = b.handle_message(
        "Power went off at 9pm last night in Lagos. I have jollof rice, chicken stew, fresh milk and eggs in the fridge.",
        first.session,
    )
    assert "Was the chicken" not in second.text and "Raw chicken" not in second.text
    assert second.text.count("THROW AWAY") >= 4
