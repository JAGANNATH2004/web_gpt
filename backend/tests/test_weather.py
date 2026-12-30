from collections.abc import Generator
from datetime import date, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.weather_client import WeatherClient, get_weather_client
from app.utils.formatters import compute_historical_summary, interpret_wmo_code


def _build_mock_transport(call_log: list[str], fail_url_substring: str | None = None) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        call_log.append(url)

        if fail_url_substring and fail_url_substring in url:
            return httpx.Response(500, json={"error": "upstream failure"})

        if "geocoding-api.open-meteo.com" in url:
            name = request.url.params.get("name", "").lower()
            if "unknowncity" in name:
                return httpx.Response(200, json={})
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "name": "Tirupati",
                            "admin1": "Andhra Pradesh",
                            "country": "India",
                            "latitude": 13.6288,
                            "longitude": 79.4192,
                            "timezone": "Asia/Kolkata",
                        }
                    ]
                },
            )

        if "archive-api.open-meteo.com" in url:
            return httpx.Response(
                200,
                json={
                    "daily": {
                        "time": ["2026-12-01", "2026-12-02", "2026-12-03"],
                        "temperature_2m_max": [30.0, 31.5, 29.0],
                        "temperature_2m_min": [21.0, 22.0, 20.5],
                        "temperature_2m_mean": [25.5, 26.8, 24.7],
                        "precipitation_sum": [0.0, 4.2, 1.8],
                        "wind_speed_10m_max": [14.0, 18.5, 12.0],
                        "relative_humidity_2m_mean": [65.0, 72.0, 68.0],
                    }
                },
            )

        if "api.open-meteo.com/v1/forecast" in url:
            if "current" in request.url.params:
                return httpx.Response(
                    200,
                    json={
                        "timezone": "Asia/Kolkata",
                        "current": {
                            "time": "2026-12-29T14:30",
                            "temperature_2m": 28.4,
                            "apparent_temperature": 30.1,
                            "relative_humidity_2m": 62,
                            "precipitation": 0.2,
                            "weather_code": 61,
                            "wind_speed_10m": 15.6,
                        },
                        "hourly": {
                            "time": ["2026-12-29T13:00", "2026-12-29T14:00", "2026-12-29T15:00"],
                            "precipitation_probability": [20, 65, 50],
                        },
                    },
                )
            return httpx.Response(
                200,
                json={
                    "timezone": "Asia/Kolkata",
                    "daily": {
                        "time": ["2026-12-29", "2026-12-30"],
                        "weather_code": [0, 95],
                        "temperature_2m_max": [31.2, 29.8],
                        "temperature_2m_min": [20.4, 21.1],
                        "precipitation_sum": [0.0, 12.5],
                        "precipitation_probability_max": [10, 85],
                        "wind_speed_10m_max": [16.0, 42.0],
                    },
                    "hourly": {
                        "time": [f"2026-12-29T{h:02d}:00" for h in range(24)],
                        "temperature_2m": [24.0 + (h % 6) for h in range(24)],
                        "relative_humidity_2m": [60.0] * 24,
                        "precipitation_probability": [15] * 24,
                        "wind_speed_10m": [12.0] * 24,
                        "weather_code": [2] * 24,
                    },
                },
            )

        return httpx.Response(404)

    return httpx.MockTransport(handler)


@pytest.fixture()
def call_log() -> list[str]:
    return []


@pytest.fixture()
def client(call_log: list[str]) -> Generator[TestClient, None, None]:
    mock_weather_client = WeatherClient(transport=_build_mock_transport(call_log))
    app.dependency_overrides[get_weather_client] = lambda: mock_weather_client
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_wmo_code_interpretation_and_summary() -> None:
    assert interpret_wmo_code(0) == ("Clear sky", "clear")
    assert interpret_wmo_code(95) == ("Thunderstorm", "thunderstorm")
    assert interpret_wmo_code(None) == ("Unknown", "cloudy")

    summary = compute_historical_summary(
        [
            {"temp_mean_c": 24.0, "temp_max_c": 30.0, "temp_min_c": 18.0, "precipitation_mm": 2.0, "wind_speed_max_kmh": 20.0, "humidity_mean_pct": 60.0},
            {"temp_mean_c": 26.0, "temp_max_c": 32.0, "temp_min_c": 20.0, "precipitation_mm": 3.5, "wind_speed_max_kmh": 25.0, "humidity_mean_pct": 70.0},
        ]
    )
    assert summary["avg_temp_c"] == 25.0
    assert summary["total_precipitation_mm"] == 5.5
    assert summary["max_wind_speed_kmh"] == 25.0


def test_search_locations(client: TestClient) -> None:
    resp = client.get("/api/weather/search", params={"q": "Tirupati"})
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) == 1
    assert data[0]["name"] == "Tirupati"
    assert data[0]["country"] == "India"


def test_current_weather_and_ttl_cache(client: TestClient, call_log: list[str]) -> None:
    first = client.get("/api/weather/current", params={"city": "Tirupati"})
    assert first.status_code == 200
    payload = first.json()
    assert payload["temperature_c"] == 28.4
    assert payload["humidity_pct"] == 62.0
    assert payload["wind_speed_kmh"] == 15.6
    assert payload["rain_probability_pct"] == 65.0
    assert payload["condition"] == "Slight rain"

    initial_calls = len(call_log)
    second = client.get("/api/weather/current", params={"city": "Tirupati"})
    assert second.status_code == 200
    assert len(call_log) == initial_calls  # Served from TTL cache


def test_forecast_endpoint(client: TestClient) -> None:
    resp = client.get("/api/weather/forecast", params={"city": "Tirupati", "days": 2})
    assert resp.status_code == 200
    data = resp.json()
    assert data["days"] == 2
    assert data["daily"][1]["condition"] == "Thunderstorm"
    assert len(data["hourly"]) == 24


def test_historical_endpoint_and_summary(client: TestClient) -> None:
    resp = client.get(
        "/api/weather/historical",
        params={"city": "Tirupati", "start_date": "2026-12-01", "end_date": "2026-12-03"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["days_count"] == 3
    assert data["summary"]["total_precipitation_mm"] == 6.0
    assert data["summary"]["max_temp_c"] == 31.5


def test_weather_validation_and_not_found(client: TestClient) -> None:
    assert client.get("/api/weather/current").status_code == 400
    assert client.get("/api/weather/current", params={"city": "unknowncity"}).status_code == 404

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    today = date.today().isoformat()
    bad_range = client.get(
        "/api/weather/historical",
        params={"city": "Tirupati", "start_date": today, "end_date": tomorrow},
    )
    assert bad_range.status_code == 400


def test_upstream_error_returns_502() -> None:
    failing_client = WeatherClient(
        transport=_build_mock_transport([], fail_url_substring="api.open-meteo.com")
    )
    app.dependency_overrides[get_weather_client] = lambda: failing_client
    try:
        with TestClient(app) as test_client:
            resp = test_client.get("/api/weather/current", params={"city": "Tirupati"})
            assert resp.status_code == 502
    finally:
        app.dependency_overrides.clear()
