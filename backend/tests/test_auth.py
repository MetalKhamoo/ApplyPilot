from fastapi.testclient import TestClient
from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app.core.security import verify_password
from app.db.session import engine
from app.models.user import User


def test_health_endpoint(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["app"] == "ApplyPilot"
    assert isinstance(data["gemini_configured"], bool)


def test_all_required_tables_exist() -> None:
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    expected = {
        "users",
        "candidate_profiles",
        "skills",
        "resumes",
        "resume_versions",
        "companies",
        "company_watchlists",
        "jobs",
        "job_skills",
        "job_matches",
        "applications",
        "application_documents",
        "application_answers",
        "application_events",
        "notifications",
        "automation_settings",
        "automation_logs",
        "source_integrations",
    }
    assert expected.issubset(tables)


def test_register_success_hashes_password_and_issues_jwt(
    client: TestClient, db_session: Session
) -> None:
    payload = {
        "email": "Candidate@Example.com",
        "password": "Password123",
        "full_name": "Aarav Sharma",
    }
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201

    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == "candidate@example.com"
    assert body["user"]["full_name"] == "Aarav Sharma"
    assert "hashed_password" not in body["user"]

    stored_user = db_session.scalar(select(User).where(User.email == "candidate@example.com"))
    assert stored_user is not None
    assert stored_user.hashed_password != "Password123"
    assert verify_password("Password123", stored_user.hashed_password)


def test_register_duplicate_email_returns_409(client: TestClient) -> None:
    payload = {
        "email": "dup@example.com",
        "password": "Password123",
        "full_name": "First User",
    }
    first = client.post("/api/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post(
        "/api/auth/register",
        json={
            "email": "DUP@example.com",
            "password": "Password456",
            "full_name": "Second User",
        },
    )
    assert second.status_code == 409


def test_register_weak_password_returns_422(client: TestClient) -> None:
    response = client.post(
        "/api/auth/register",
        json={
            "email": "weak@example.com",
            "password": "onlyletters",
            "full_name": "Weak Password",
        },
    )
    assert response.status_code == 422


def test_login_success_and_protected_me_endpoint(client: TestClient) -> None:
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "loginuser@example.com",
            "password": "SecurePass99",
            "full_name": "Login User",
        },
    )
    assert reg.status_code == 201

    login_resp = client.post(
        "/api/auth/login",
        json={"email": "loginuser@example.com", "password": "SecurePass99"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    me_data = me_resp.json()
    assert me_data["email"] == "loginuser@example.com"
    assert me_data["full_name"] == "Login User"
    assert me_data["is_active"] is True


def test_login_invalid_credentials_returns_401(client: TestClient) -> None:
    client.post(
        "/api/auth/register",
        json={
            "email": "wrongpw@example.com",
            "password": "ValidPassword1",
            "full_name": "Wrong Pw",
        },
    )
    resp = client.post(
        "/api/auth/login",
        json={"email": "wrongpw@example.com", "password": "IncorrectPassword1"},
    )
    assert resp.status_code == 401


def test_protected_endpoint_requires_valid_jwt(client: TestClient) -> None:
    no_auth = client.get("/api/auth/me")
    assert no_auth.status_code == 401

    bad_auth = client.get("/api/auth/me", headers={"Authorization": "Bearer not.a.real.jwt"})
    assert bad_auth.status_code == 401
