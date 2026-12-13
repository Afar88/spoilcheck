"""Turn everyday time phrases ("2pm", "this morning", "3 hours ago") into
timezone-aware datetimes in the user's local zone.

Vague phrases are resolved to the *earliest* reasonable clock time, because an
earlier start means a longer time out of the fridge, which leans safe. The
caller is told when a time was assumed so the reply can say so.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

_WORD_NUMBERS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "half an": 0.5, "half a": 0.5,
}

# Vague parts of the day -> (hour, minute). Earliest plausible time = lean safe.
_PARTS_OF_DAY: dict[str, tuple[int, int]] = {
    "early this morning": (5, 0),
    "this morning": (6, 0),
    "morning": (6, 0),
    "breakfast": (6, 0),
    "this afternoon": (12, 0),
    "afternoon": (12, 0),
    "lunch": (12, 0),
    "this evening": (16, 0),
    "evening": (16, 0),
    "dinner": (17, 0),
    "tonight": (18, 0),
}


@dataclass
class ParsedTime:
    when: datetime
    text: str
    assumed: bool  # True for vague phrases we turned into a clock time


_CLOCK_RE = re.compile(
    r"(?<![\d:])(?P<h>[01]?\d|2[0-3])(?::|\.)?(?P<m>[0-5]\d)?\s*(?P<ampm>a\.?m\.?|p\.?m\.?)(?![a-z])"
    r"|(?<![\d:])(?P<h24>[01]?\d|2[0-3]):(?P<m24>[0-5]\d)(?![\d])",
    re.IGNORECASE,
)
_AGO_RE = re.compile(
    r"(?P<n>\d+(?:\.\d+)?|a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|half an|half a)"
    r"\s*(?P<unit>hours?|hrs?|h|minutes?|mins?)\s+ago",
    re.IGNORECASE,
)
_FOR_RE = re.compile(
    r"(?:for|since)\s+(?:about\s+|around\s+)?(?P<n>\d+(?:\.\d+)?|a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|half an|half a)"
    r"\s*(?P<unit>hours?|hrs?|minutes?|mins?)",
    re.IGNORECASE,
)


def _to_number(token: str) -> float:
    token = token.lower()
    if token in _WORD_NUMBERS:
        return float(_WORD_NUMBERS[token])
    return float(token)


def _at_clock(now: datetime, hour: int, minute: int, day_offset: int = 0) -> datetime:
    candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0) + timedelta(days=day_offset)
    if day_offset == 0 and candidate > now + timedelta(minutes=5):
        # "2pm" said at 1am means yesterday afternoon.
        candidate -= timedelta(days=1)
    return candidate


def parse_time(text: str, now: datetime) -> ParsedTime | None:
    """Find the first time expression in ``text``. ``now`` must be tz-aware."""
    lowered = text.lower()

    match = _AGO_RE.search(lowered)
    if match:
        amount = _to_number(match.group("n"))
        unit = match.group("unit")
        delta = timedelta(minutes=amount) if unit.startswith("m") else timedelta(hours=amount)
        return ParsedTime(now - delta, match.group(0), False)

    match = _FOR_RE.search(lowered)
    if match:
        amount = _to_number(match.group("n"))
        unit = match.group("unit")
        delta = timedelta(minutes=amount) if unit.startswith("m") else timedelta(hours=amount)
        return ParsedTime(now - delta, match.group(0), False)

    yesterday = "yesterday" in lowered or "last night" in lowered
    day_offset = -1 if yesterday else 0

    match = _CLOCK_RE.search(lowered)
    if match:
        if match.group("h") is not None:
            hour = int(match.group("h")) % 12
            minute = int(match.group("m") or 0)
            if match.group("ampm").lower().startswith("p"):
                hour += 12
        else:
            hour = int(match.group("h24"))
            minute = int(match.group("m24"))
        return ParsedTime(_at_clock(now, hour, minute, day_offset), match.group(0).strip(), False)

    if re.search(r"\bnoon\b|\bmidday\b", lowered):
        return ParsedTime(_at_clock(now, 12, 0, day_offset), "noon", False)
    if re.search(r"\bmidnight\b", lowered):
        when = now.replace(hour=0, minute=0, second=0, microsecond=0)
        return ParsedTime(when, "midnight", False)

    if "last night" in lowered:
        return ParsedTime(_at_clock(now, 18, 0, -1), "last night", True)
    for phrase, (hour, minute) in _PARTS_OF_DAY.items():
        if re.search(rf"\b{re.escape(phrase)}\b", lowered):
            label = f"yesterday {phrase}" if yesterday else phrase
            return ParsedTime(_at_clock(now, hour, minute, day_offset), label, True)
    if yesterday:
        return ParsedTime(_at_clock(now, 6, 0, -1), "yesterday", True)
    if re.search(r"\b(just now|just cooked|just made|freshly cooked|just finished)\b", lowered):
        return ParsedTime(now, "just now", False)
    return None


def fmt_clock(when: datetime, now: datetime) -> str:
    """'16:00', 'tomorrow 14:00' or 'Mon 09:00' in the user's local zone."""
    local = when.astimezone(now.tzinfo)
    day_diff = (local.date() - now.date()).days
    clock = local.strftime("%H:%M")
    if day_diff == 0:
        return clock
    if day_diff == 1:
        return f"tomorrow {clock}"
    if day_diff == -1:
        return f"yesterday {clock}"
    return local.strftime("%a %d %b %H:%M")


def fmt_duration(hours: float) -> str:
    if hours < 1:
        return f"{max(1, round(hours * 60))} min"
    if hours < 10:
        whole = int(hours)
        minutes = round((hours - whole) * 60)
        if minutes == 60:
            whole, minutes = whole + 1, 0
        return f"{whole} h {minutes:02d} min" if minutes else f"{whole} h"
    return f"{round(hours)} h"
