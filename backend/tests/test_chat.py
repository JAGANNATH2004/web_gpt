from collections.abc import Generator
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.api.routes.chat import get_nlp_engine
from app.core.database import Base, get_db
from app.main import app
from app.services.nlp_engine import WeatherGPTEngine, parse_weather_query
from app.services.weather_client import WeatherClient


def _mock_weather_transport() -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "geocoding-api.open-meteo.com" in url:
            name = request.url.params.get("name", "")
            if "unknown" in name.lower():
                return httpx.Response(200, json={})
            return httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "name": name.title(),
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
                        "time": ["2026-12-01", "2026-12-02"],
                        "temperature_2m_max": [30.0, 31.0],
                        "temperature_2m_min": [21.0, 22.0],
                        "temperature_2m_mean": [25.5, 26.5],
                        "precipitation_sum": [1.0, 2.5],
                        "wind_speed_10m_max": [15.0, 17.0],
                        "relative_humidity_2m_mean": [65.0, 68.0],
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
                            "time": "2026-12-29T14:00",
                            "temperature_2m": 31.0,
                            "apparent_temperature": 33.2,
                            "relative_humidity_2m": 58,
                            "precipitation": 0.0,
                            "weather_code": 2,
                            "wind_speed_10m": 14.0,
                        },
                        "hourly": {
                            "time": ["2026-12-29T14:00"],
                            "precipitation_probability": [20],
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
                        "temperature_2m_max": [42.5, 30.0],
                        "temperature_2m_min": [24.0, 22.0],
                        "precipitation_sum": [0.0, 32.0],
                        "precipitation_probability_max": [5, 90],
                        "wind_speed_10m_max": [18.0, 52.0],
                    },
                    "hourly": {
                        "time": ["2026-12-29T00:00"],
                        "temperature_2m": [25.0],
                        "relative_humidity_2m": [60.0],
                        "precipitation_probability": [5],
                        "wind_speed_10m": [10.0],
                        "weather_code": [0],
                    },
                },
            )
        return httpx.Response(404)

    return httpx.MockTransport(handler)


@pytest.fixture()
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    db_file = tmp_path / "test_chat.db"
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


def _make_auth_header(client: TestClient, email: str) -> dict[str, str]:
    client.post(
        "/api/auth/register",
        json={"full_name": "Test User", "email": email, "password": "StrongPassword123"},
    )
    resp = client.post("/api/auth/login", json={"email": email, "password": "StrongPassword123"})
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_parse_weather_query_intents_and_entities() -> None:
    q1 = parse_weather_query("What's the weather in Tirupati right now?")
    assert q1.intent == "current_weather"
    assert q1.city == "Tirupati"

    q2 = parse_weather_query("Give me a 5-day forecast for New Delhi")
    assert q2.intent == "forecast"
    assert q2.city == "New Delhi"
    assert q2.forecast_days == 5

    q3 = parse_weather_query("Any severe storm alerts for Chennai?")
    assert q3.intent == "alerts"
    assert q3.city == "Chennai"

    q4 = parse_weather_query("Historical weather trend in Bengaluru last 14 days")
    assert q4.intent == "historical_trend"
    assert q4.city == "Bengaluru"
    assert q4.historical_days == 14

    q5 = parse_weather_query("Will it rain tomorrow?", last_city="Hyderabad")
    assert q5.intent == "forecast"
    assert q5.city == "Hyderabad"
    assert q5.forecast_days == 2

    q6 = parse_weather_query("Hello!")
    assert q6.intent == "greeting"
    assert q6.city is None


def test_chat_uses_gemini_with_model_fallback_chain(db_session: Session) -> None:
    calls: list[str] = []

    def fake_llm(model: str, prompt: str) -> str:
        calls.append(model)
        if model == "gemini-3.5-flash-lite":
            raise RuntimeError("503 temporary spike")
        assert "31.0" in prompt
        return "It is currently 31.0°C and partly cloudy in Tirupati."

    mock_engine = WeatherGPTEngine(
        weather_client=WeatherClient(transport=_mock_weather_transport()),
        api_key="dummy-key",
        models=["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"],
        llm_caller=fake_llm,
    )
    app.dependency_overrides[get_db] = lambda: (yield db_session)
    app.dependency_overrides[get_nlp_engine] = lambda: mock_engine
    try:
        with TestClient(app) as client:
            headers = _make_auth_header(client, "chat1@example.com")
            resp = client.post(
                "/api/chat/ask",
                json={"message": "What is the weather in Tirupati?"},
                headers=headers,
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["ai_provider"] == "gemini"
            assert data["model_used"] == "gemini-3.1-flash-lite"
            assert data["location"] == "Tirupati"
            assert data["weather_data"]["temperature_c"] == 31.0
            assert calls == ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]

            # Follow-up question without city reuses session's last city ("Tirupati")
            follow_up = client.post(
                "/api/chat/ask",
                json={"message": "Any storm alerts?", "session_id": data["session_id"]},
                headers=headers,
            )
            assert follow_up.status_code == 200
            f_data = follow_up.json()
            assert f_data["intent"] == "alerts"
            assert f_data["location"] == "Tirupati"
            assert len(f_data["weather_data"]["risks"]) >= 2
    finally:
        app.dependency_overrides.clear()


def test_chat_fallback_when_no_api_key_and_session_isolation(db_session: Session) -> None:
    fallback_engine = WeatherGPTEngine(
        weather_client=WeatherClient(transport=_mock_weather_transport()),
        api_key="",
        llm_caller=None,
    )
    app.dependency_overrides[get_db] = lambda: (yield db_session)
    app.dependency_overrides[get_nlp_engine] = lambda: fallback_engine
    try:
        with TestClient(app) as client:
            headers_a = _make_auth_header(client, "usera@example.com")
            headers_b = _make_auth_header(client, "userb@example.com")

            resp = client.post(
                "/api/chat/ask",
                json={"message": "Historical weather trend in Chennai last week"},
                headers=headers_a,
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["ai_provider"] == "fallback"
            assert "Historical Weather Summary for Chennai" in data["assistant_message"]["content"]
            session_id = data["session_id"]

            # User A sees the session
            sessions_a = client.get("/api/chat/sessions", headers=headers_a).json()
            assert len(sessions_a) == 1
            assert sessions_a[0]["message_count"] == 2

            detail_a = client.get(f"/api/chat/sessions/{session_id}", headers=headers_a)
            assert detail_a.status_code == 200
            assert len(detail_a.json()["messages"]) == 2

            # User B cannot access or delete User A's session
            assert client.get(f"/api/chat/sessions/{session_id}", headers=headers_b).status_code == 404
            assert client.delete(f"/api/chat/sessions/{session_id}", headers=headers_b).status_code == 404

            # User A deletes session cleanly
            assert client.delete(f"/api/chat/sessions/{session_id}", headers=headers_a).status_code == 204
            assert client.get(f"/api/chat/sessions/{session_id}", headers=headers_a).status_code == 404
    finally:
        app.dependency_overrides.clear()
