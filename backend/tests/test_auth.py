from collections.abc import Generator
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

import app.models  # noqa: F401
from app.core.database import Base, get_db
from app.core.security import create_access_token
from app.main import app
from app.models import AlertPreference, ChatMessage, ChatSession, SavedLocation, User, WeatherAlert


@pytest.fixture()
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    db_file = tmp_path / "test_weathergpt.db"
    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )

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
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def _register(client: TestClient, email: str = "geethika@example.com", password: str = "SecurePass123"):
    return client.post(
        "/api/auth/register",
        json={"full_name": "M. Geethika", "email": email, "password": password},
    )


def test_register_creates_user_and_default_alert_preferences(client: TestClient, db_session: Session) -> None:
    resp = _register(client)
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == "geethika@example.com"
    assert data["full_name"] == "M. Geethika"
    assert "hashed_password" not in data
    assert "password" not in data

    user = db_session.get(User, data["id"])
    assert user is not None
    assert user.hashed_password != "SecurePass123"
    assert user.alert_preference is not None
    assert user.alert_preference.heatwave_temp_c == 40.0


def test_register_duplicate_email_returns_409(client: TestClient) -> None:
    first = _register(client, email="dup@example.com")
    assert first.status_code == 201
    second = _register(client, email="DUP@example.com")
    assert second.status_code == 409


def test_login_and_me_flow(client: TestClient) -> None:
    _register(client)
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "GEETHIKA@example.com", "password": "SecurePass123"},
    )
    assert login_resp.status_code == 200
    token_data = login_resp.json()
    assert token_data["token_type"] == "bearer"
    assert token_data["user"]["email"] == "geethika@example.com"

    me_resp = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token_data['access_token']}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "geethika@example.com"


def test_login_invalid_credentials_returns_401(client: TestClient) -> None:
    _register(client)
    wrong_pw = client.post(
        "/api/auth/login",
        json={"email": "geethika@example.com", "password": "WrongPassword"},
    )
    assert wrong_pw.status_code == 401

    unknown_email = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.com", "password": "SecurePass123"},
    )
    assert unknown_email.status_code == 401


def test_me_rejects_missing_invalid_and_expired_tokens(client: TestClient) -> None:
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401

    expired = create_access_token(subject=1, expires_delta=timedelta(minutes=-5))
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401


def test_update_profile_and_change_password(client: TestClient) -> None:
    _register(client, email="profile@example.com", password="OldPassword123")
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "profile@example.com", "password": "OldPassword123"},
    )
    headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    # Update name
    upd = client.patch("/api/auth/me", json={"full_name": "Geethika M."}, headers=headers)
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Geethika M."

    # Reject blank/short name after trim
    bad_name = client.patch("/api/auth/me", json={"full_name": "  A  "}, headers=headers)
    assert bad_name.status_code == 400

    # Reject wrong current password
    wrong = client.post(
        "/api/auth/change-password",
        json={"current_password": "NotRightPassword", "new_password": "NewPassword456"},
        headers=headers,
    )
    assert wrong.status_code == 400

    # Reject reusing identical password
    same = client.post(
        "/api/auth/change-password",
        json={"current_password": "OldPassword123", "new_password": "OldPassword123"},
        headers=headers,
    )
    assert same.status_code == 400

    # Valid password change
    ok = client.post(
        "/api/auth/change-password",
        json={"current_password": "OldPassword123", "new_password": "NewPassword456"},
        headers=headers,
    )
    assert ok.status_code == 200

    # Old password fails, new password works
    assert client.post(
        "/api/auth/login", json={"email": "profile@example.com", "password": "OldPassword123"}
    ).status_code == 401
    assert client.post(
        "/api/auth/login", json={"email": "profile@example.com", "password": "NewPassword456"}
    ).status_code == 200


def test_user_model_relationships_and_cascade_delete(db_session: Session) -> None:
    user = User(
        full_name="Test User",
        email="cascade@example.com",
        hashed_password="hashed-value",
    )
    user.alert_preference = AlertPreference()
    location = SavedLocation(
        city_name="Tirupati",
        region="Andhra Pradesh",
        country="India",
        latitude=13.6288,
        longitude=79.4192,
        is_default=True,
    )
    user.saved_locations.append(location)
    session = ChatSession(title="Tirupati forecast")
    session.messages.append(ChatMessage(role="user", content="Will it rain today?", intent="forecast"))
    user.chat_sessions.append(session)
    user.alerts.append(
        WeatherAlert(
            location=location,
            city_name="Tirupati",
            alert_type="heatwave",
            severity="high",
            title="High Temperature Warning",
            description="Temperature exceeds 40°C",
            threshold_value=40.0,
        )
    )
    db_session.add(user)
    db_session.commit()

    assert db_session.query(SavedLocation).count() == 1
    assert db_session.query(ChatSession).count() == 1
    assert db_session.query(ChatMessage).count() == 1
    assert db_session.query(WeatherAlert).count() == 1
    assert db_session.query(AlertPreference).count() == 1

    db_session.delete(user)
    db_session.commit()

    assert db_session.query(SavedLocation).count() == 0
    assert db_session.query(ChatSession).count() == 0
    assert db_session.query(ChatMessage).count() == 0
    assert db_session.query(WeatherAlert).count() == 0
    assert db_session.query(AlertPreference).count() == 0
