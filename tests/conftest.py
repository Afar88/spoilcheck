from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest

from spoilcheck.config import Settings
from spoilcheck.weather import WeatherContext

LAGOS = ZoneInfo("Africa/Lagos")
NOW = datetime(2026, 12, 14, 17, 30, tzinfo=LAGOS)


def weather_at(temp: float, assumed: bool = False) -> WeatherContext:
    hourly = [(NOW - timedelta(hours=h), temp) for h in range(0, 30)]
    return WeatherContext(timezone=LAGOS, location_label="Lagos, Nigeria", current_c=temp, hourly=hourly, assumed=assumed)


@pytest.fixture
def now() -> datetime:
    return NOW


@pytest.fixture
def mild() -> WeatherContext:
    return weather_at(28.0)


@pytest.fixture
def hot() -> WeatherContext:
    return weather_at(35.0)


@pytest.fixture
def settings() -> Settings:
    return Settings(
        nebius_api_key=None,
        nebius_base_url="https://api.tokenfactory.nebius.com/v1/",
        nebius_model="meta-llama/Llama-3.3-70B-Instruct",
        default_timezone="Africa/Lagos",
        cards_enabled=True,
        use_llm_phrasing=True,
        agent_name="spoilcheck-test",
        agent_seed=None,
        agent_port=8000,
    )
