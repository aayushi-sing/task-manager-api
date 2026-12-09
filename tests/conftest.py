"""
Shared pytest fixtures for the entire test suite.

Key design decisions:
- A separate MySQL database (taskdb_test) is used so tests never touch
  real data. Create it with:
      CREATE DATABASE taskdb_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
  and add TEST_DATABASE_URL to your .env file.

- Tables are created once per test session (not per test) for speed.
  Between tests, data is cleared via DELETE statements rather than
  dropping/recreating tables -- fast enough for this suite size.

- Three pre-built users (admin, manager, employee) are available as
  fixtures so individual tests don't need to repeat registration boilerplate.
  Each user fixture also provides a pre-authenticated client so tests
  can call protected endpoints without manually handling tokens.
"""
import os
import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
load_dotenv() 

from app.auth.security import hash_password
from app.database import Base, get_db
from app.main import app
from app.models import user, task, category  # noqa: F401
from app.models.user import User, UserRole

# ---------------------------------------------------------------------------
# Test database setup
# ---------------------------------------------------------------------------

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "mysql+pymysql://root:yourpassword@localhost:3306/taskdb_test",
)

test_engine = create_engine(TEST_DATABASE_URL, echo=False, pool_pre_ping=True)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


@pytest.fixture(scope="session", autouse=True)
def create_test_tables():
    """Create all tables once at the start of the test session."""
    Base.metadata.create_all(bind=test_engine)
    yield


@pytest.fixture(autouse=True)
def clean_tables():
    """
    Clear all data between tests so each test starts with a clean slate.
    Order matters: delete child tables before parents to avoid FK errors.
    """
    yield
    with test_engine.connect() as conn:
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 0"))
        conn.execute(text("DELETE FROM tasks"))
        conn.execute(text("DELETE FROM categories"))
        conn.execute(text("DELETE FROM users"))
        conn.execute(text("SET FOREIGN_KEY_CHECKS = 1"))
        conn.commit()


def override_get_db():
    """Replace the real DB session with the test DB session."""
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


# ---------------------------------------------------------------------------
# Base client (no auth)
# ---------------------------------------------------------------------------

@pytest.fixture()
def client():
    return TestClient(app)


# ---------------------------------------------------------------------------
# User + authenticated client fixtures
# ---------------------------------------------------------------------------

def _create_and_login(email: str, password: str, role: UserRole) -> dict:
    """Seed a user with the requested role, then log in through the API."""
    with TestingSessionLocal() as db:
        db.add(User(
            email=email,
            full_name=f"Test {role.value.capitalize()}",
            hashed_password=hash_password(password),
            role=role,
        ))
        db.commit()

    c = TestClient(app)
    login_resp = c.post("/auth/login", data={
        "username": email,
        "password": password,
    })
    assert login_resp.status_code == 200, f"Login failed: {login_resp.json()}"

    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    profile = c.get("/auth/me", headers=headers)
    assert profile.status_code == 200, f"Profile lookup failed: {profile.json()}"
    assert profile.json()["role"] == role.value
    return {
        "user": profile.json(),
        "token": token,
        "headers": headers,
    }


@pytest.fixture()
def admin():
    return _create_and_login("admin@test.com", "password123", UserRole.ADMIN)


@pytest.fixture()
def manager():
    return _create_and_login("manager@test.com", "password123", UserRole.MANAGER)


@pytest.fixture()
def employee():
    return _create_and_login("employee@test.com", "password123", UserRole.EMPLOYEE)


@pytest.fixture()
def admin_client(admin):
    """Independent TestClient with Admin auth headers."""
    c = TestClient(app)
    c.headers.update(admin["headers"])
    return c


@pytest.fixture()
def manager_client(manager):
    """Independent TestClient with Manager auth headers."""
    c = TestClient(app)
    c.headers.update(manager["headers"])
    return c


@pytest.fixture()
def employee_client(employee):
    """Independent TestClient with Employee auth headers."""
    c = TestClient(app)
    c.headers.update(employee["headers"])
    return c
