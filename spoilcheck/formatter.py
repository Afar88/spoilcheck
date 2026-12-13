"""Deterministic, template-based reply. Always available, no LLM needed."""

from __future__ import annotations

from .models import Assessment, ItemVerdict, Verdict
from .timeparse import fmt_clock

TAGLINE = "Power's out. What can you still eat?"

ICONS: dict[Verdict, str] = {
    Verdict.THROW_AWAY: "🔴",
    Verdict.RE_BOIL: "🟠",
    Verdict.EAT_NOW: "🟡",
    Verdict.KEEP: "🟢",
    Verdict.CHECK_FIRST: "❓",
}

DISCLAIMER = (
    "_Lower-risk guidance from WHO, USDA FSIS and UK FSA rules, not a guarantee. "
    "When in doubt, throw it out. If anyone has severe vomiting, bloody diarrhoea or signs of dehydration, get medical help._"
)

HELP_TEXT = (
    "Hi, I'm **Spoilcheck**. _Power's out. What can you still eat?_\n\nTell me what food you have, where it's been, and when the power went off, "
    "and I'll sort each item into EAT NOW, RE-BOIL, KEEP or THROW AWAY with a deadline.\n\n"
    "Example: _\"Power went off at 2pm in Lagos. I have a pot of stew on the stove from 10am, rice in the fridge "
    "and raw chicken in the freezer. No generator.\"_\n\n"
    "Tell me if a baby, someone pregnant, elderly or sick will eat it, and I'll use stricter limits."
)


def verdict_heading(v: ItemVerdict, now_text_fn) -> str:  # type: ignore[no-untyped-def]
    label = v.verdict.value
    if v.deadline is not None:
        connector = "until" if v.verdict == Verdict.KEEP else "by"
        label = f"{label} {connector} {now_text_fn(v.deadline)}"
    return label


def format_assessment(a: Assessment) -> str:
    def clock(dt):  # type: ignore[no-untyped-def]
        return fmt_clock(dt, a.now)

    lines: list[str] = []
    header = "**Spoilcheck**"
    bits = []
    if a.location_label:
        bits.append(a.location_label)
    if a.temp_c is not None:
        bits.append(f"{a.temp_c:.0f} °C now (Open-Meteo)")
    elif a.temp_assumed:
        bits.append("assuming 32 °C+")
    bits.append(f"checked {a.now.strftime('%H:%M')}")
    lines.append(f"{header} · {' · '.join(bits)}")
    lines.append("")

    for v in a.verdicts:
        heading = verdict_heading(v, clock)
        flag = " _(closest match, unsure)_" if v.uncertain and v.verdict != Verdict.CHECK_FIRST and v.category.endswith("unknown") else ""
        lines.append(f"{ICONS[v.verdict]} **{heading}** — {v.item}{flag}: {v.reason}.")
        for note in v.assumptions:
            lines.append(f"   ↳ _{note}_")
    if not a.verdicts:
        lines.append("I couldn't find any food in your message.")

    if a.plan:
        lines.append("")
        lines.append("**Plan, in order**")
        for i, step in enumerate(a.plan, 1):
            lines.append(f"{i}. {step}")
    if a.questions:
        lines.append("")
        lines.append("**I need to know**")
        for q in a.questions:
            lines.append(f"- {q}")
    if a.notes:
        lines.append("")
        for n in a.notes:
            lines.append(f"_{n}_")
    lines.append("")
    lines.append(DISCLAIMER)
    return "\n".join(lines)
