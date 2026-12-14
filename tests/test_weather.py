from __future__ import annotations

import httpx

from spoilcheck.weather import FORECAST_URL, GEOCODE_URL, get_weather

GEO = {"results": [{"name": "Lagos", "latitude": 6.45, "longitude": 3.39, "country": "Nigeria", "timezone": "Africa/Lagos"}]}
FORECAST = {
    "timezone": "Africa/Lagos",
    "current": {"time": "2026-12-14T17:30", "temperature_2m": 31.4},
    "hourly": {"time": ["2026-12-14T14:00", "2026-12-14T15:00"], "temperature_2m": [33.0, 32.1]},
}


def client_for(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_weather_happy_path():
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).startswith(GEOCODE_URL):
            assert request.url.params["name"] == "Lagos"
            return httpx.Response(200, json=GEO)
        assert str(request.url).startswith(FORECAST_URL)
        assert request.url.params["timezone"] == "auto"
        return httpx.Response(200, json=FORECAST)

    w = get_weather("Lagos", client=client_for(handler))
    assert not w.assumed
    assert w.current_c == 31.4
    assert w.timezone.key == "Africa/Lagos"
    assert w.location_label == "Lagos, Nigeria"
    start, end = w.hourly[0][0], w.hourly[-1][0]
    assert w.max_between(start, end) == 33.0


def test_weather_service_down_falls_back_hot():
    w = get_weather("Lagos", client=client_for(lambda r: httpx.Response(503)))
    assert w.assumed and "32" in (w.note or "")
    from datetime import datetime, timezone
    t = datetime.now(timezone.utc)
    assert w.max_between(t, t) > 32.2


def test_weather_network_error_falls_back():
    def boom(request):
        raise httpx.ConnectError("no network")

    w = get_weather("Lagos", client=client_for(boom))
    assert w.assumed


def test_unknown_city_falls_back():
    w = get_weather("Atlantis", client=client_for(lambda r: httpx.Response(200, json={})))
    assert w.assumed and "Atlantis" in (w.note or "")


def test_no_city_falls_back_to_default_zone():
    w = get_weather(None, default_tz="Africa/Accra")
    assert w.assumed and w.timezone.key == "Africa/Accra"


def test_forecast_down_keeps_city_timezone():
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).startswith(GEOCODE_URL):
            return httpx.Response(200, json={"results": [{"name": "Accra", "latitude": 5.6, "longitude": -0.2, "timezone": "Africa/Accra"}]})
        return httpx.Response(429)

    w = get_weather("Accra", client=client_for(handler))
    assert w.assumed and w.timezone.key == "Africa/Accra"
