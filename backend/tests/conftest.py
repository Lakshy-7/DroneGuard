import os
import tempfile
from pathlib import Path

# Isolated database and data folder; must be set before the app is imported.
_tmp = Path(tempfile.mkdtemp(prefix="dg-test-"))
os.environ.update(DATABASE_URL=f"sqlite:///{(_tmp / 'test.db').as_posix()}", DATA_DIR=str(_tmp),
                  APP_ENV="development", SECRET_KEY="test-secret-key-that-is-long-enough-0123456789",
                  ENCRYPTION_KEY="", REDIS_URL="", ENABLE_REAL_DRONE_COMMANDS="false",
                  FIREBASE_CREDENTIALS_FILE="", WEAPON_MODEL_PATH="", LOGIN_ATTEMPTS_PER_MINUTE="10",
                  RATE_LIMIT_PER_MINUTE="100000", TRUSTED_HOSTS="*")

import pytest
from fastapi.testclient import TestClient

from app.core.database import Base, engine, session_scope
from app.core.ratelimit import limiter
from app.core.security import hash_password
from app.main import app
from app.models import Role, User

PASSWORD = "TestPassword#1"


@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    limiter.reset()
    with session_scope() as db:
        for role in Role:
            name = role.value.lower()
            db.add(User(username=name, email=f"{name}@example.com", role=role,
                        password_hash=hash_password(PASSWORD)))
    with TestClient(app) as test_client:
        yield test_client


def login(client, username):
    response = client.post("/api/auth/login", json={"username": username, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return response.json()


def headers(client, username):
    return {"Authorization": f"Bearer {login(client, username)['access_token']}"}


@pytest.fixture()
def admin(client):
    return headers(client, "admin")


@pytest.fixture()
def operator(client):
    return headers(client, "operator")


@pytest.fixture()
def viewer(client):
    return headers(client, "viewer")
