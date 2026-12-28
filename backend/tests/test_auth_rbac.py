import pyotp

from tests.conftest import PASSWORD, headers, login


def test_login_and_wrong_password(client):
    assert login(client, "admin")["user"]["role"] == "ADMIN"
    bad = client.post("/api/auth/login", json={"username": "admin", "password": "nope"})
    assert bad.status_code == 401
    assert "password_hash" not in login(client, "admin")["user"]


def test_login_rate_limit(client):
    codes = [client.post("/api/auth/login", json={"username": "viewer", "password": "x"}).status_code
             for _ in range(12)]
    assert 429 in codes


def test_logout_revokes_and_refresh_rotates(client):
    tokens = login(client, "operator")
    auth = {"Authorization": f"Bearer {tokens['access_token']}"}
    fresh = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert fresh.status_code == 200
    # Reusing the rotated refresh token revokes the whole session.
    assert client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]}).status_code == 401
    assert client.get("/api/auth/me", headers=auth).status_code == 401
    auth = headers(client, "operator")
    assert client.post("/api/auth/logout", headers=auth).status_code == 200
    assert client.get("/api/auth/me", headers=auth).status_code == 401


def test_two_factor_and_recovery_code(client, admin):
    setup = client.post("/api/auth/2fa/setup", headers=admin).json()
    assert setup["qr_code"].startswith("data:image/png;base64,")
    totp = pyotp.TOTP(setup["secret"])
    codes = client.post("/api/auth/2fa/enable", headers=admin, json={"code": totp.now()}).json()["recovery_codes"]
    assert len(codes) == 8
    step = client.post("/api/auth/login", json={"username": "admin", "password": PASSWORD}).json()
    assert step["two_factor_required"] and "access_token" not in step
    challenge = step["challenge_token"]
    assert client.post("/api/auth/login/2fa", json={"challenge_token": challenge, "code": "000000x"}).status_code == 401
    ok = client.post("/api/auth/login/2fa", json={"challenge_token": challenge, "code": codes[0]})
    assert ok.status_code == 200
    again = client.post("/api/auth/login/2fa", json={"challenge_token": challenge, "code": codes[0]})
    assert again.status_code == 401  # recovery codes are single use


def test_registration_disabled(client):
    body = {"username": "someone", "email": "a@example.com", "password": PASSWORD}
    assert client.post("/api/auth/register", json=body).status_code == 403


def test_role_permissions(client, admin, operator, viewer):
    camera = {"name": "Cam", "camera_type": "webcam", "source": "0"}
    assert client.post("/api/cameras", headers=viewer, json=camera).status_code == 403
    assert client.post("/api/cameras", headers=operator, json=camera).status_code == 403
    assert client.post("/api/cameras", headers=admin, json=camera).status_code == 201
    assert client.get("/api/users", headers=operator).status_code == 403
    assert client.get("/api/audit-logs", headers=viewer).status_code == 403
    assert client.get("/api/audit-logs", headers=admin).json()["total"] > 0
    assert client.put("/api/settings", headers=operator, json={"weapon_threshold": 0.5}).status_code == 403
    assert client.post("/api/incidents", headers=viewer, json={"title": "nope"}).status_code == 403
    assert client.get("/api/detections", headers=viewer).status_code == 403
    assert client.get("/api/cameras").status_code == 401


def test_viewer_cannot_see_restricted_camera(client, admin, viewer):
    cam = client.post("/api/cameras", headers=admin, json={
        "name": "Hidden", "camera_type": "rtsp", "source": "rtsp://bob:s3cret@10.0.0.5/live",
        "viewer_allowed": False}).json()
    assert "s3cret" not in str(cam)
    assert client.get("/api/cameras", headers=viewer).json() == []
    assert client.post(f"/api/cameras/{cam['id']}/stream-ticket", headers=viewer).status_code == 404
    client.post("/api/demo/scenario", headers=admin, json={"scenario": "weapon", "camera_id": cam["id"]})
    assert client.get("/api/alerts", headers=viewer).json()["total"] == 0


def test_user_management_revokes_sessions(client, admin, operator):
    uid = next(u["id"] for u in client.get("/api/users", headers=admin).json() if u["username"] == "operator")
    assert client.put(f"/api/users/{uid}", headers=admin, json={"is_active": False}).status_code == 200
    assert client.get("/api/auth/me", headers=operator).status_code == 401
    weak = {"username": "newbie", "email": "n@example.com", "password": "short", "role": "VIEWER"}
    assert client.post("/api/users", headers=admin, json=weak).status_code == 422
