"""Live air temperature from Open-Meteo (free, no API key).

Endpoints (verified with live HTTP calls on 2026-12-14):
  Geocoding: https://geocoding-api.open-meteo.com/v1/search?name=Lagos&count=1
  Forecast:  https://api.open-meteo.com/v1/forecast?latitude=..&longitude=..
             &current=temperature_2m&hourly=temperature_2m&past_days=1
             &forecast_days=1&timezone=auto
Docs: https://open-meteo.com/en/docs and https://open-meteo.com/en/docs/geocoding-api

If anything fails we never crash: we fall back to assuming it is hotter than
32 C (so the strict 1-hour rule applies) and the reply says so.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from . import guidance

log = logging.getLogger(__name__)

GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


@dataclass
class WeatherContext:
    """Temperatures for the user's place, or an explicit hot assumption."""

    timezone: ZoneInfo
    location_label: str | None = None
    current_c: float | None = None
    hourly: list[tuple[datetime, float]] = field(default_factory=list)
    assumed: bool = False  # True when we could not get live data
    note: str | None = None

    def max_between(self, start: datetime, end: datetime) -> float:
        """Hottest reading between ``start`` and ``end`` (inclusive of 'now')."""
        if self.assumed:
            return guidance.FALLBACK_ASSUMED_TEMP_C
        readings = [t for when, t in self.hourly if start <= when <= end]
        if self.current_c is not None:
            readings.append(self.current_c)
        if not readings:
            return guidance.FALLBACK_ASSUMED_TEMP_C
        return max(readings)


def _zone(name: str | None, default_tz: str) -> ZoneInfo:
    for candidate in (name, default_tz, "UTC"):
        if not candidate:
            continue
        try:
            return ZoneInfo(candidate)
        except (ZoneInfoNotFoundError, ValueError):
            continue
    return ZoneInfo("UTC")


def fallback(default_tz: str, location: str | None, reason: str, tz_name: str | None = None) -> WeatherContext:
    return WeatherContext(
        timezone=_zone(tz_name, default_tz),
        location_label=location,
        assumed=True,
        note=(
            f"I couldn't get live weather ({reason}), so I'm assuming it's hotter than "
            f"32 °C and using the stricter 1-hour limit."
        ),
    )


def get_weather(
    location: str | None,
    default_tz: str = "Africa/Lagos",
    client: httpx.Client | None = None,
    timeout: float = 6.0,
) -> WeatherContext:
    """Look up the place and its temperatures. Never raises."""
    if not location:
        return fallback(default_tz, None, "no city given")
    owns_client = client is None
    http = client or httpx.Client(timeout=timeout)
    place_tz: str | None = None
    try:
        geo = http.get(GEOCODE_URL, params={"name": location, "count": 1, "language": "en", "format": "json"})
        geo.raise_for_status()
        results = (geo.json() or {}).get("results") or []
        if not results:
            return fallback(default_tz, location, f"couldn't find '{location}'")
        place = results[0]
        place_tz = place.get("timezone")
        tz = _zone(place_tz, default_tz)
        label = ", ".join(p for p in (place.get("name"), place.get("country")) if p)

        fc = http.get(
            FORECAST_URL,
            params={
                "latitude": place["latitude"],
                "longitude": place["longitude"],
                "current": "temperature_2m",
                "hourly": "temperature_2m",
                "past_days": 1,
                "forecast_days": 1,
                "timezone": "auto",
            },
        )
        fc.raise_for_status()
        data = fc.json() or {}
        tz = _zone(data.get("timezone"), tz.key)
        current = (data.get("current") or {}).get("temperature_2m")
        hourly_block = data.get("hourly") or {}
        hourly: list[tuple[datetime, float]] = []
        for stamp, temp in zip(hourly_block.get("time", []), hourly_block.get("temperature_2m", [])):
            if temp is None:
                continue
            hourly.append((datetime.fromisoformat(stamp).replace(tzinfo=tz), float(temp)))
        if current is None and not hourly:
            return fallback(default_tz, label or location, "no temperature in the response")
        return WeatherContext(
            timezone=tz,
            location_label=label or location,
            current_c=float(current) if current is not None else None,
            hourly=hourly,
        )
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        log.warning("weather lookup failed: %s", exc)
        return fallback(default_tz, location, "weather service unavailable", place_tz)
    finally:
        if owns_client:
            http.close()
