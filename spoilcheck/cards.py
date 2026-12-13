"""ASI:One Interactive Cards (custom element tree).

Spec: https://innovationlab.fetch.ai/resources/docs/interactive-cards/asi-interactive-cards
- One ``MetadataContent`` block with keys card_protocol_version="1",
  requires_card_interaction="true", card_kind, card_payload (JSON string).
- Payload <= 64 KB, element-tree depth <= 8 (root counts as 1).
- If ASI:One rejects a card it falls back to the plain text, so the text reply
  is always complete on its own.

We build two cards:
- a follow-up *form* when a key fact is missing (storage / time / ice crystals);
- the final *plan* card with one collapsible row per food and two buttons.
"""

from __future__ import annotations

import json
from typing import Any

from .models import Assessment, Verdict
from .timeparse import fmt_clock

MAX_PAYLOAD_BYTES = 64 * 1024
MAX_DEPTH = 8

_BADGE = {
    Verdict.THROW_AWAY: "danger",
    Verdict.RE_BOIL: "warning",
    Verdict.EAT_NOW: "warning",
    Verdict.KEEP: "success",
    Verdict.CHECK_FIRST: "info",
}

STORAGE_OPTIONS = [
    {"value": "fridge", "label": "In the fridge"},
    {"value": "freezer", "label": "In the freezer"},
    {"value": "room", "label": "Out (stove / counter)"},
    {"value": "hot", "label": "Still bubbling on the fire"},
]


def depth(node: Any, level: int = 1) -> int:
    """Element-tree depth as ASI:One counts it (root = 1)."""
    if not isinstance(node, dict):
        return level - 1
    deepest = level
    for child in node.get("children", []) or []:
        deepest = max(deepest, depth(child, level + 1))
    for item in node.get("items", []) or []:
        for child in item.get("children", []) or []:
            deepest = max(deepest, depth(child, level + 2))
    return deepest


def validate(payload: dict[str, Any]) -> bool:
    encoded = json.dumps(payload)
    return len(encoded.encode("utf-8")) <= MAX_PAYLOAD_BYTES and depth(payload.get("root", {})) <= MAX_DEPTH


def to_metadata(payload: dict[str, Any], terminal: bool = False) -> dict[str, str]:
    """The ``MetadataContent.metadata`` dict (all values must be strings)."""
    meta = {
        "card_protocol_version": "1",
        "requires_card_interaction": "true",
        "card_kind": "custom",
        "card_payload": json.dumps(payload),
        "preferred_drawer_width_px": "480",
    }
    if terminal:
        meta["is_terminal"] = "true"
    return meta


def followup_card(a: Assessment) -> dict[str, Any] | None:
    """A small form asking only for the missing facts."""
    children: list[dict[str, Any]] = []
    asked_outage = False
    for v in a.verdicts:
        if not v.question_field or v.item_index is None:
            continue
        i = v.item_index
        if v.question_field == "storage":
            children.append({"type": "input", "name": f"q{i}_storage", "kind": "select", "label": f"Where was the {v.item.lower()}?",
                             "options": STORAGE_OPTIONS, "required": False})
            if v.question and "when was it cooked" in v.question:
                children.append({"type": "input", "name": f"q{i}_since", "kind": "time",
                                 "label": f"If it was out: when was the {v.item.lower()} cooked?", "required": False})
        elif v.question_field == "since":
            children.append({"type": "input", "name": f"q{i}_since", "kind": "time", "label": f"When was the {v.item.lower()} cooked / made / taken out?",
                             "required": False})
        elif v.question_field == "ice_crystals":
            children.append({"type": "input", "name": f"q{i}_ice", "kind": "select", "label": f"Does the {v.item.lower()} still have ice crystals?",
                             "options": [{"value": "yes", "label": "Yes, still icy"}, {"value": "no", "label": "No, fully thawed"}], "required": False})
        elif v.question_field == "outage" and not asked_outage:
            asked_outage = True
            children.append({"type": "input", "name": "outage", "kind": "time", "label": "What time did the power go off?", "required": False})
    if not children:
        return None
    children.append({
        "type": "group", "direction": "row", "gap": 8, "children": [
            {"type": "button", "label": "Update my plan", "primary": True, "action": {"selection": {"action": "answer"}}},
            {"type": "button", "label": "I don't know", "action": {"selection": {"action": "dont_know"}, "bypass_required_validation": True}},
        ],
    })
    payload = {"root": {"type": "section", "title": "A few quick answers", "subtitle": "So I can time each food", "children": children}}
    return payload if validate(payload) else None


def plan_card(a: Assessment) -> dict[str, Any] | None:
    items = []
    for v in a.verdicts:
        title = v.verdict.value
        if v.deadline is not None:
            title += (" until " if v.verdict == Verdict.KEEP else " by ") + fmt_clock(v.deadline, a.now)
        items.append({
            "label": v.item,
            "subtitle": title,
            "badge": {"label": v.verdict.value, "variant": _BADGE[v.verdict]},
            "default_open": v.verdict in (Verdict.THROW_AWAY, Verdict.RE_BOIL, Verdict.EAT_NOW),
            "children": [{"type": "text", "value": v.reason[:600] + "."}],
        })
    if not items:
        return None
    steps = [{"type": "text", "value": f"{i}. {step}"} for i, step in enumerate(a.plan, 1)]
    subtitle = " · ".join(b for b in (a.location_label, f"{a.temp_c:.0f} °C" if a.temp_c is not None else None) if b)
    root = {
        "type": "section",
        "title": "Your food plan",
        "subtitle": subtitle or "Power cut plan",
        "children": [
            {"type": "accordion", "items": items},
            {"type": "divider"},
            {"type": "heading", "value": "Do this, in order", "level": 3},
            *steps,
            {"type": "text", "value": "Lower-risk guidance, not a guarantee. When in doubt, throw it out.", "style": "muted"},
            {"type": "group", "direction": "row", "gap": 8, "children": [
                {"type": "button", "label": "Power is back", "primary": True, "action": {"selection": {"action": "power_back"}}},
                {"type": "button", "label": "Start over", "action": {"selection": {"action": "reset"}, "bypass_required_validation": True}},
            ]},
        ],
    }
    payload = {"root": root}
    return payload if validate(payload) else None


def card_for(a: Assessment) -> dict[str, str] | None:
    """Pick the right card for this assessment and return its metadata."""
    payload = followup_card(a) if a.questions else None
    if payload is None:
        payload = plan_card(a)
    return to_metadata(payload) if payload else None
