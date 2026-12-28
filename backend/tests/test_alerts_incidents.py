import cv2
import numpy as np
import pytest
from starlette.websockets import WebSocketDisconnect

from tests.conftest import login


def scenario(client, auth, **body):
    return client.post("/api/demo/scenario", headers=auth, json={"scenario": "weapon", **body})


def jpeg():
    return cv2.imencode(".jpg", np.zeros((64, 64, 3), np.uint8))[1].tobytes()


def test_severity_thresholds_and_escalation(client, admin):
    assert scenario(client, admin, confidence=0.50).json()["alert"] is None  # below 0.70
    high = scenario(client, admin, confidence=0.75).json()["alert"]
    assert high["severity"] == "HIGH" and not high["auto_escalated"] and high["is_simulated"]
    merged = scenario(client, admin, confidence=0.95).json()["alert"]
    assert merged["id"] == high["id"] and merged["occurrence_count"] == 2
    assert merged["severity"] == "CRITICAL" and merged["auto_escalated"]
    assert client.put("/api/settings", headers=admin, json={"weapon_threshold": 0.99}).status_code == 200
    assert scenario(client, admin, confidence=0.95).json()["alert"] is None
    assert client.put("/api/settings", headers=admin, json={"weapon_threshold": 5}).status_code == 422
    assert client.put("/api/settings", headers=admin, json={"bogus": 1}).status_code == 422


def test_alert_workflow_search_and_notifications(client, operator, viewer):
    alert = scenario(client, operator).json()["alert"]
    url = f"/api/alerts/{alert['id']}"
    assert client.post(url + "/acknowledge", headers=viewer, json={}).status_code == 403
    assert client.post(url + "/acknowledge", headers=operator, json={}).json()["status"] == "ACKNOWLEDGED"
    assert client.post(url + "/resolve", headers=operator, json={"note": "checked"}).json()["status"] == "RESOLVED"
    assert client.post(url + "/resolve", headers=operator, json={}).status_code == 409
    assert client.get("/api/alerts?severity=CRITICAL&search=SIMULATED", headers=viewer).json()["total"] == 1
    assert client.get("/api/alerts?status=NEW", headers=viewer).json()["total"] == 0
    assert client.get("/api/notifications", headers=operator).json()["unread"] == 1


def test_websocket_auth_and_broadcast(client, operator):
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "token": "bad"})
        with pytest.raises(WebSocketDisconnect):
            ws.receive_json()
    token = login(client, "viewer")["access_token"]
    with client.websocket_connect("/ws") as ws:
        ws.send_json({"type": "auth", "token": token})
        assert ws.receive_json()["event"] == "ready"
        ws.send_json({"type": "subscribe", "topics": ["alerts"]})
        assert ws.receive_json()["data"]["topics"] == ["alerts"]
        scenario(client, operator)
        message = ws.receive_json()
        assert message["topic"] == "alerts" and message["event"] == "created"


def test_incident_lifecycle(client, admin, operator, viewer):
    alert = scenario(client, operator).json()["alert"]
    created = client.post("/api/incidents", headers=operator, json={
        "title": "Gate check", "severity": "HIGH", "alert_ids": [alert["id"]]})
    assert created.status_code == 201, created.text
    incident = created.json()
    assert len(incident["alerts"]) == 1 and len(incident["detections"]) == 1
    url = f"/api/incidents/{incident['id']}"
    me = client.get("/api/auth/me", headers=operator).json()["id"]
    assert client.put(url, headers=operator, json={"assigned_to": me}).json()["assigned_username"] == "operator"
    assert client.put(url, headers=operator, json={"status": "CLOSED"}).status_code == 409
    for status in ("INVESTIGATING", "RESOLVED"):
        assert client.put(url, headers=operator, json={"status": status}).json()["status"] == status
    client.post(url + "/notes", headers=operator, json={"text": "=cmd() looks fine"})
    files = {"file": ("photo.jpg", jpeg(), "image/jpeg")}
    up = client.post(url + "/evidence", headers=operator, files=files)
    assert up.status_code == 201
    fake = {"file": ("virus.jpg", b"MZ not an image", "image/jpeg")}
    assert client.post(url + "/evidence", headers=operator, files=fake).status_code == 422
    got = client.get(f"{url}/evidence/{up.json()['id']}", headers=operator)
    assert got.content == jpeg()
    assert client.get(url + "/report.pdf", headers=viewer).content.startswith(b"%PDF")
    assert b"Gate check" in client.get("/api/incidents/export.csv", headers=viewer).content
    assert client.put(url, headers=operator, json={"status": "CLOSED"}).status_code == 200
    assert client.post(url + "/notes", headers=operator, json={"text": "late"}).status_code == 409
    assert client.put(url, headers=operator, json={"status": "OPEN"}).status_code == 403
    types = [e["event_type"] for e in client.get(url, headers=viewer).json()["events"]]
    for expected in ("created", "alert_linked", "assigned", "status", "note", "evidence"):
        assert expected in types
    assert client.delete(url, headers=operator).status_code == 403
    assert client.delete(url, headers=admin).status_code == 200


def test_evidence_is_encrypted_on_disk(client, operator):
    from app.core.config import settings
    incident = client.post("/api/incidents", headers=operator, json={"title": "Encryption"}).json()
    client.post(f"/api/incidents/{incident['id']}/evidence", headers=operator,
                files={"file": ("a.jpg", jpeg(), "image/jpeg")})
    stored = list(settings.evidence_dir.glob("*.enc"))
    assert stored and not any(p.read_bytes().startswith(b"\xff\xd8\xff") for p in stored)


def test_bulk_dashboard_analytics(client, operator):
    ids = [scenario(client, operator).json()["alert"]["id"],
           client.post("/api/demo/scenario", headers=operator, json={"scenario": "crowd"}).json()["alert"]["id"]]
    assert client.post("/api/alerts/bulk", headers=operator, json={"ids": ids, "action": "acknowledge"}
                       ).json()["updated"] == 2
    counts = client.get("/api/dashboard", headers=operator).json()["counts"]
    assert counts["active_alerts"] == 2 and counts["total_detections"] == 2
    data = client.get("/api/analytics?days=7", headers=operator).json()
    assert data["totals"]["alerts"] == 2
    real_only = client.get("/api/analytics?days=7&include_simulated=false", headers=operator).json()
    assert real_only["totals"]["alerts"] == 0
    assert client.get("/api/analytics/report.pdf", headers=operator).content.startswith(b"%PDF")
    assert client.get("/api/analytics/report.csv", headers=operator).status_code == 200
