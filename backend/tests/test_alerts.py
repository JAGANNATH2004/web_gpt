from collections.abc import Generator
from datetime import date
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import Base, get_db
from app.main import app
from app.models import AlertPreference
from app.schemas.weather import DailyForecastItem, ForecastResponse, LocationResult
from app.services.alert_service import evaluate_forecast_alerts, fetch_weatherapi_alerts
from app.services.weather_client import WeatherClient, get_weather_client


def _mock_open_meteo_transport() -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "geocoding-api.open-meteo.com" in url:
            name = request.url.params.get("name", "Tirupati")
            if "unknown" in name.lower():
                return httpx.Response(200, json={})
            coords = {
                "tirupati": (13.6288, 79.4192, "Andhra Pradesh"),
                "chennai": (13.0827, 80.2707, "Tamil Nadu"),
            }
            lat, lon, region = coords.get(name.lower(), (17.385, 78.4867, "Telangana"))
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "name": name.title(),
                            "admin1": region,
                            "country": "India",
                            "latitude": lat,
                            "longitude": lon,
                            "timezone": "Asia/Kolkata",
                        }
                    ]
                },
            )

        if "api.open-meteo.com/v1/forecast" in url:
            return httpx.Response(
                200,
                json={
                    "timezone": "Asia/Kolkata",
                    "daily": {
                        "time": ["2026-12-29", "2026-12-30", "2026-12-31"],
                        "weather_code": [0, 99, 65],
                        "temperature_2m_max": [44.5, 32.0, 29.0],
                        "temperature_2m_min": [28.0, 24.0, 22.0],
                        "precipitation_sum": [0.0, 45.0, 5.0],
                        "precipitation_probability_max": [10, 95, 70],
                        "wind_speed_10m_max": [20.0, 62.0, 15.0],
                    },
                    "hourly": {
                        "time": ["2026-12-29T00:00"],
                        "temperature_2m": [28.0],
                        "relative_humidity_2m": [55.0],
                        "precipitation_probability": [10],
                        "wind_speed_10m": [12.0],
                        "weather_code": [0],
                    },
                },
            )
        return httpx.Response(404)

    return httpx.MockTransport(handler)


@pytest.fixture()
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    db_file = tmp_path / "test_alerts.db"
    test_engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})

    @event.listens_for(test_engine, "connect")
    def _enable_fk(dbapi_conn, _conn_record) -> None:
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        test_engine.dispose()


@pytest.fixture()
def client(db_session: Session, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    monkeypatch.setattr(settings, "ENABLE_SCHEDULER", False)
    monkeypatch.setattr(settings, "WEATHERAPI_KEY", "")
    mock_weather = WeatherClient(transport=_mock_open_meteo_transport())
    app.dependency_overrides[get_db] = lambda: (yield db_session)
    app.dependency_overrides[get_weather_client] = lambda: mock_weather
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _auth_header(client: TestClient, email: str) -> dict[str, str]:
    client.post(
        "/api/auth/register",
        json={"full_name": "Alert User", "email": email, "password": "StrongPassword123"},
    )
    token = client.post(
        "/api/auth/login", json={"email": email, "password": "StrongPassword123"}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_evaluate_forecast_alerts_thresholds() -> None:
    forecast = ForecastResponse(
        location=LocationResult(name="Tirupati", latitude=13.62, longitude=79.42),
        days=2,
        daily=[
            DailyForecastItem(
                date=date(2026, 12, 29),
                temp_max_c=44.5,
                temp_min_c=27.0,
                rain_probability_pct=10,
                precipitation_mm=0.0,
                wind_speed_max_kmh=20.0,
                weather_code=0,
                condition="Clear sky",
                icon_key="clear",
            ),
            DailyForecastItem(
                date=date(2026, 12, 30),
                temp_max_c=30.0,
                temp_min_c=22.0,
                rain_probability_pct=95,
                precipitation_mm=45.0,
                wind_speed_max_kmh=78.0,
                weather_code=99,
                condition="Thunderstorm with heavy hail",
                icon_key="thunderstorm",
            ),
        ],
        hourly=[],
    )
    pref = AlertPreference(
        user_id=1, alerts_enabled=True, heatwave_temp_c=40.0, heavy_rain_mm=20.0, high_wind_kmh=50.0
    )
    alerts = evaluate_forecast_alerts("Tirupati", forecast, pref)
    types = {a["alert_type"] for a in alerts}
    assert types == {"heatwave", "heavy_rain", "storm", "high_wind"}
    assert all(a["severity"] == "severe" for a in alerts)


@pytest.mark.anyio
async def test_fetch_weatherapi_alerts_parses_and_handles_errors() -> None:
    ok_transport = httpx.MockTransport(
        lambda _req: httpx.Response(
            200,
            json={
                "alerts": {
                    "alert": [
                        {
                            "headline": "Cyclone Warning",
                            "severity": "Extreme",
                            "desc": "Severe cyclonic storm approaching coast.",
                        }
                    ]
                }
            },
        )
    )
    parsed = await fetch_weatherapi_alerts(13.08, 80.27, api_key="test-key", transport=ok_transport)
    assert len(parsed) == 1
    assert parsed[0]["alert_type"] == "advisory"
    assert parsed[0]["severity"] == "severe"
    assert parsed[0]["title"] == "Cyclone Warning"

    fail_transport = httpx.MockTransport(lambda _req: httpx.Response(500, json={"error": "down"}))
    assert await fetch_weatherapi_alerts(13.08, 80.27, api_key="test-key", transport=fail_transport) == []


def test_locations_crud_and_alert_check_dedup(client: TestClient) -> None:
    headers_a = _auth_header(client, "alerta@example.com")
    headers_b = _auth_header(client, "alertb@example.com")

    # Add locations
    loc1 = client.post("/api/locations", json={"city_name": "Tirupati"}, headers=headers_a)
    assert loc1.status_code == 201
    assert loc1.json()["is_default"] is True

    dup = client.post("/api/locations", json={"city_name": "Tirupati"}, headers=headers_a)
    assert dup.status_code == 409

    loc2 = client.post(
        "/api/locations", json={"city_name": "Chennai", "is_default": True}, headers=headers_a
    )
    assert loc2.status_code == 201
    assert loc2.json()["is_default"] is True

    # User B cannot delete User A's location
    assert client.delete(f"/api/locations/{loc1.json()['id']}", headers=headers_b).status_code == 404

    # Trigger alert check — generates heatwave, heavy_rain, storm, high_wind per location
    first_check = client.post("/api/alerts/check", headers=headers_a)
    assert first_check.status_code == 200
    f_data = first_check.json()
    assert f_data["checked_locations"] == 2
    assert f_data["new_alerts_count"] == 8  # 4 alerts x 2 locations

    # Running check again deduplicates within 12 hours
    second_check = client.post("/api/alerts/check", headers=headers_a)
    assert second_check.status_code == 200
    assert second_check.json()["new_alerts_count"] == 0

    # Mark one alert read, then mark all remaining read
    active = client.get("/api/alerts/active", params={"unread_only": True}, headers=headers_a).json()
    assert len(active) == 8
    first_id = active[0]["id"]
    assert client.patch(f"/api/alerts/{first_id}/read", headers=headers_a).json()["is_read"] is True
    assert client.post("/api/alerts/read-all", headers=headers_a).json()["marked_read"] == 7
    assert client.get("/api/alerts/active", params={"unread_only": True}, headers=headers_a).json() == []

    # Disable alerts via preferences
    upd = client.put(
        "/api/alerts/preferences",
        json={"alerts_enabled": False, "heatwave_temp_c": 42.0, "heavy_rain_mm": 30.0, "high_wind_kmh": 60.0},
        headers=headers_a,
    )
    assert upd.status_code == 200
    assert upd.json()["alerts_enabled"] is False
    disabled_check = client.post("/api/alerts/check", headers=headers_a)
    assert disabled_check.json()["checked_locations"] == 0
    assert disabled_check.json()["new_alerts_count"] == 0
