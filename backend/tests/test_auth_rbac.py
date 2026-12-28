from concurrent.futures import ThreadPoolExecutor

import pyotp

from app.core.database import session_scope
from app.models import RegistrationLock, Role, User
from tests.conftest import PASSWORD, headers, login


def _empty_user_store():
    with session_scope() as db:
        db.query(User).delete(synchronize_session=False)
        db.get(RegistrationLock, 1).registration_closed = False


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
    body = {"full_name": "Someone", "username": "someone", "email": "a@example.com",
            "password": PASSWORD, "confirm_password": PASSWORD}
    response = client.post("/api/auth/register", json=body)
    assert response.status_code == 403
    assert "Public registration is disabled" in response.json()["detail"]


def test_first_registration_creates_admin_and_disables_registration(client):
    _empty_user_store()
    assert client.get("/api/auth/config").json()["allow_registration"] is True
    body = {"full_name": "First Admin", "username": "first-admin", "email": "first@example.com",
            "password": PASSWORD, "confirm_password": PASSWORD}

    created = client.post("/api/auth/register", json=body)
    assert created.status_code == 201, created.text
    assert created.json()["role"] == "ADMIN"
    assert "password_hash" not in created.json()

    with session_scope() as db:
        user = db.query(User).one()
        assert user.role == Role.ADMIN
        assert user.password_hash != PASSWORD
    assert client.get("/api/auth/config").json()["allow_registration"] is False
    with session_scope() as db:
        db.query(User).delete(synchronize_session=False)
    assert client.get("/api/auth/config").json()["allow_registration"] is False
    assert client.post("/api/auth/register", json={
        **body, "username": "second-admin", "email": "second@example.com",
    }).status_code == 403


def test_first_registration_rejects_role_password_mismatch_and_weak_password(client):
    _empty_user_store()
    body = {"full_name": "First Admin", "username": "first-admin", "email": "first@example.com",
            "password": PASSWORD, "confirm_password": PASSWORD}

    selected_role = client.post("/api/auth/register", json={**body, "role": "VIEWER"})
    assert selected_role.status_code == 422
    mismatch = client.post("/api/auth/register", json={**body, "confirm_password": "different"})
    assert mismatch.status_code == 422
    assert mismatch.json()["detail"] == "Passwords do not match"
    weak = client.post("/api/auth/register", json={**body, "password": "short", "confirm_password": "short"})
    assert weak.status_code == 422
    assert "at least 10 characters" in weak.json()["detail"]


def test_concurrent_first_registrations_create_only_one_admin(client):
    _empty_user_store()

    def register(index):
        return client.post("/api/auth/register", json={
            "full_name": f"First Admin {index}",
            "username": f"first-admin-{index}",
            "email": f"first-{index}@example.com",
            "password": PASSWORD,
            "confirm_password": PASSWORD,
        })

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(register, (1, 2)))

    assert sorted(response.status_code for response in responses) == [201, 403]
    with session_scope() as db:
        users = db.query(User).all()
        assert len(users) == 1
        assert users[0].role == Role.ADMIN


def test_admin_user_creation_reports_duplicate_username_and_email(client, admin):
    duplicate_username = client.post("/api/users", headers=admin, json={
        "username": "viewer", "email": "new@example.com", "password": PASSWORD, "role": "VIEWER",
    })
    assert duplicate_username.status_code == 409
    assert duplicate_username.json()["detail"] == "Username already in use"

    duplicate_email = client.post("/api/users", headers=admin, json={
        "username": "new-user", "email": "viewer@example.com", "password": PASSWORD, "role": "VIEWER",
    })
    assert duplicate_email.status_code == 409
    assert duplicate_email.json()["detail"] == "Email already in use"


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
