from datetime import timedelta
from pathlib import Path

import pytest

from app.ai import behavior, weapon
from app.ai.base import Found
from app.ai.tracker import Tracker
from app.alerts import engine as alert_engine
from app.core.config import DEV_SECRET, Settings, settings
from app.core.database import session_scope, utcnow
from app.models import Alert, Severity, User
from tests.conftest import login


def test_production_refuses_development_secrets():
    with pytest.raises(RuntimeError):
        Settings(APP_ENV="production", SECRET_KEY=DEV_SECRET).validate_runtime()


def test_production_refuses_sqlite_database():
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        Settings(APP_ENV="production", DATABASE_URL="sqlite:///local.db",
                 SECRET_KEY="production-secret-that-is-long-enough-123",
                 ENCRYPTION_KEY="configured").validate_runtime()


def test_production_forces_password_change_and_disables_demo(client, monkeypatch):
    with session_scope() as db:
        db.query(User).filter(User.username == "operator").update({"must_change_password": True})
    auth = {"Authorization": f"Bearer {login(client, 'operator')['access_token']}"}
    monkeypatch.setattr(settings, "APP_ENV", "production")
    assert client.get("/api/dashboard", headers=auth).status_code == 403
    assert client.get("/api/auth/me", headers=auth).status_code == 200
    changed = client.post("/api/auth/change-password", headers=auth,
                          json={"current_password": "TestPassword#1", "new_password": "BrandNewPass#2"})
    assert changed.status_code == 200
    assert client.get("/api/dashboard", headers=auth).status_code == 200
    assert client.post("/api/demo/scenario", headers=auth, json={"scenario": "weapon"}).status_code == 403


def test_expired_account_is_refused(client):
    with session_scope() as db:
        db.query(User).filter(User.username == "viewer").update(
            {"access_expires_at": utcnow() - timedelta(days=1)})
    assert client.post("/api/auth/login", json={"username": "viewer", "password": "TestPassword#1"}
                       ).status_code == 401


def test_unacknowledged_high_alert_escalates(client, operator):
    client.post("/api/demo/scenario", headers=operator, json={"scenario": "weapon", "confidence": 0.75})
    with session_scope() as db:
        db.query(Alert).update({"created_at": utcnow() - timedelta(hours=1)})
    with session_scope() as db:
        assert alert_engine.escalate_stale(db) == 1
        assert db.query(Alert).one().severity == Severity.CRITICAL


def test_loitering_heuristic():
    tracker = Tracker(max_age=100)
    events = []
    for second in range(0, 40, 2):
        tracks = tracker.update([Found("person", "person", 0.9, [10, 10, 50, 130])], float(second))
        events += behavior.analyse(tracks, float(second), loiter_seconds=30)
    assert [kind for kind, _ in events] == ["loitering"]


def test_coco_model_is_rejected_as_weapon_model(monkeypatch):
    pytest.importorskip("ultralytics")
    model = Path(__file__).resolve().parents[1] / "models_weights" / "yolov8n.pt"
    if not model.exists():
        pytest.skip("yolov8n.pt not downloaded")
    monkeypatch.setattr(settings, "WEAPON_MODEL_PATH", str(model))
    state = weapon.status()
    assert not state["available"] and "not a weapon model" in state["message"]


def test_biometric_device_key_sign_in(client, operator):
    key = "k" * 40
    assert client.post("/api/auth/biometric/register", headers=operator, json={"device_key": key}).status_code == 200
    ok = client.post("/api/auth/biometric/login", json={"username": "operator", "device_key": key})
    assert ok.status_code == 200 and ok.json()["access_token"]
    bad = client.post("/api/auth/biometric/login", json={"username": "operator", "device_key": "x" * 40})
    assert bad.status_code == 401
