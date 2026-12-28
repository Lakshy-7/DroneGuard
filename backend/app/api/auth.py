"""Login, logout, refresh, registration, TOTP two-factor, recovery codes and biometric binding."""
import base64
import hmac
import io
import time
from datetime import timedelta

import jwt
import pyotp
import qrcode
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.crypto import decrypt_text, encrypt_text
from app.core.database import get_db, utcnow
from app.core.deps import client_ip, current_user
from app.core.ratelimit import limiter
from app.core.security import (create_token, decode_token, hash_password, new_recovery_codes, password_problem,
                               sha256, verify_password)
from app.models import RegistrationLock, Role, User, UserSession
from app.schemas import schemas as s
from app.services import audit
from app.services.serialize import row

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
_DUMMY_HASH = hash_password("not-a-real-password")  # equalises timing for unknown users


def _throttle(request: Request, username: str) -> None:
    if not limiter.allow(f"login:{client_ip(request)}:{username.lower()}", settings.LOGIN_ATTEMPTS_PER_MINUTE):
        raise HTTPException(429, "Too many attempts. Wait a minute and try again.")


def _usable(user: User) -> bool:
    return user.is_active and not (user.access_expires_at and user.access_expires_at < utcnow())


def _tokens(db: Session, user: User, session: UserSession) -> dict:
    refresh = create_token(user.id, "refresh", timedelta(days=settings.REFRESH_TOKEN_DAYS), sid=session.id)
    session.refresh_jti = decode_token(refresh, "refresh")["jti"]
    return {"access_token": create_token(user.id, "access", timedelta(minutes=settings.ACCESS_TOKEN_MINUTES),
                                         sid=session.id),
            "refresh_token": refresh, "token_type": "bearer", "user": row(user)}


def _start_session(db: Session, user: User, request: Request, action: str) -> dict:
    session = UserSession(user_id=user.id, refresh_jti="", ip_address=client_ip(request))
    db.add(session)
    db.flush()
    tokens = _tokens(db, user, session)
    audit.record(db, user, action, "session", session.id, ip=client_ip(request))
    db.commit()
    return tokens


def _totp_ok(user: User, code: str) -> bool:
    """Accept the current or adjacent time step once only (prevents replay)."""
    totp = pyotp.TOTP(decrypt_text(user.totp_secret))
    now_step = int(time.time()) // totp.interval
    for step in (now_step - 1, now_step, now_step + 1):
        if step > user.totp_last_step and hmac.compare_digest(totp.at(step * totp.interval), code):
            user.totp_last_step = step
            return True
    return False


@router.post("/login")
def login(body: s.LoginIn, request: Request, db: Session = Depends(get_db)):
    _throttle(request, body.username)
    user = db.query(User).filter(User.username == body.username).first()
    valid = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if not user or not valid or not _usable(user):
        audit.record(db, None, "login_failed", username=body.username, ip=client_ip(request))
        db.commit()
        raise HTTPException(401, "Invalid username or password")
    if user.totp_enabled:
        return {"two_factor_required": True,
                "challenge_token": create_token(user.id, "2fa", timedelta(minutes=5))}
    return _start_session(db, user, request, "login")


@router.post("/login/2fa")
def login_2fa(body: s.TwoFactorIn, request: Request, db: Session = Depends(get_db)):
    try:
        user = db.get(User, int(decode_token(body.challenge_token, "2fa")["sub"]))
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(401, "Sign-in expired; enter your password again")
    if not user or not _usable(user) or not user.totp_enabled:
        raise HTTPException(401, "Sign-in not allowed")
    _throttle(request, "2fa:" + user.username)
    code = body.code.strip().lower()
    if not _totp_ok(user, code):
        hashed = sha256(code)
        if hashed not in user.recovery_codes:
            audit.record(db, user, "2fa_failed", ip=client_ip(request))
            db.commit()
            raise HTTPException(401, "Invalid authentication code")
        user.recovery_codes = [c for c in user.recovery_codes if c != hashed]
        audit.record(db, user, "recovery_code_used", ip=client_ip(request))
    return _start_session(db, user, request, "login_2fa")


@router.post("/refresh")
def refresh(body: s.RefreshIn, db: Session = Depends(get_db)):
    try:
        payload = decode_token(body.refresh_token, "refresh")
        session = db.get(UserSession, int(payload["sid"]))
        user = db.get(User, int(payload["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "Invalid or expired refresh token")
    if not session or session.revoked or not user or not _usable(user):
        raise HTTPException(401, "Session is no longer valid")
    if payload["jti"] != session.refresh_jti:  # a rotated token was reused: assume theft
        session.revoked = True
        audit.record(db, user, "refresh_token_reuse", "session", session.id)
        db.commit()
        raise HTTPException(401, "Session revoked")
    tokens = _tokens(db, user, session)
    db.commit()
    return tokens


@router.post("/logout")
def logout(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.get(UserSession, request.state.session_id).revoked = True
    audit.record(db, user, "logout", ip=client_ip(request))
    db.commit()
    return {"message": "Signed out"}


@router.get("/config")
def public_config(db: Session = Depends(get_db)):
    lock = db.get(RegistrationLock, 1)
    if lock is None:
        raise HTTPException(503, "Registration is unavailable; apply the database migrations")
    return {"allow_registration": not lock.registration_closed}


def _lock_registration(db: Session) -> RegistrationLock:
    if db.get_bind().dialect.name == "sqlite":
        db.connection().exec_driver_sql("BEGIN IMMEDIATE")
    lock = db.execute(
        select(RegistrationLock).where(RegistrationLock.id == 1).with_for_update()
    ).scalar_one_or_none()
    if lock is None:
        raise HTTPException(503, "Registration is unavailable; apply the database migrations")
    return lock


@router.post("/register", status_code=201)
def register(body: s.RegisterIn, request: Request, db: Session = Depends(get_db)):
    _throttle(request, "register")
    lock = _lock_registration(db)
    if lock.registration_closed:
        raise HTTPException(403, "Public registration is disabled; ask an administrator to create your account")
    if db.query(User).count():
        lock.registration_closed = True
        db.commit()
        raise HTTPException(403, "Public registration is disabled; ask an administrator to create your account")
    if body.password != body.confirm_password:
        raise HTTPException(422, "Passwords do not match")
    if problem := password_problem(body.password):
        raise HTTPException(422, problem)
    if db.query(User).filter(User.username == body.username).first():
        raise HTTPException(409, "Username already in use")
    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(409, "Email already in use")
    user = User(username=body.username, email=body.email, full_name=body.full_name,
                password_hash=hash_password(body.password), role=Role.ADMIN)
    lock.registration_closed = True
    db.add(user)
    try:
        db.flush()
        audit.record(db, user, "register", "user", user.id, ip=client_ip(request))
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.query(User).filter(User.username == body.username).first():
            raise HTTPException(409, "Username already in use")
        if db.query(User).filter(User.email == body.email).first():
            raise HTTPException(409, "Email already in use")
        raise HTTPException(409, "Account could not be created; please try again")
    return row(user)


@router.get("/me")
def me(user: User = Depends(current_user)):
    return row(user)


@router.post("/change-password")
def change_password(body: s.PasswordChangeIn, request: Request, user: User = Depends(current_user),
                    db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, "Current password is wrong")
    if problem := password_problem(body.new_password):
        raise HTTPException(422, problem)
    if body.new_password == body.current_password:
        raise HTTPException(422, "Choose a different password")
    user.password_hash = hash_password(body.new_password)
    user.must_change_password = False
    user.biometric_hash = None
    db.query(UserSession).filter(UserSession.user_id == user.id,
                                 UserSession.id != request.state.session_id).update({"revoked": True})
    audit.record(db, user, "password_changed", ip=client_ip(request))
    db.commit()
    return {"message": "Password changed; other sessions were signed out"}


@router.post("/2fa/setup")
def setup_2fa(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.totp_enabled:
        raise HTTPException(409, "Two-factor authentication is already on")
    secret = pyotp.random_base32()
    user.totp_secret, user.totp_last_step = encrypt_text(secret), 0
    db.commit()
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.username, issuer_name="DroneGuard")
    buf = io.BytesIO()
    qrcode.make(uri).save(buf, format="PNG")
    return {"secret": secret, "otpauth_uri": uri,
            "qr_code": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()}


@router.post("/2fa/enable")
def enable_2fa(body: s.CodeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.totp_enabled or not user.totp_secret or not _totp_ok(user, body.code.strip()):
        raise HTTPException(400, "Invalid code")
    codes = new_recovery_codes()
    user.totp_enabled, user.recovery_codes = True, [sha256(c) for c in codes]
    audit.record(db, user, "2fa_enabled")
    db.commit()
    return {"recovery_codes": codes}


@router.post("/2fa/disable")
def disable_2fa(body: s.PasswordIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(400, "Password is wrong")
    user.totp_enabled, user.totp_secret, user.recovery_codes = False, None, []
    audit.record(db, user, "2fa_disabled")
    db.commit()
    return {"message": "Two-factor authentication disabled"}


@router.post("/biometric/register")
def biometric_register(body: s.BiometricRegisterIn, user: User = Depends(current_user),
                       db: Session = Depends(get_db)):
    """Bind a random device key that the phone releases only after a fingerprint check."""
    user.biometric_hash = sha256(body.device_key)
    audit.record(db, user, "biometric_registered")
    db.commit()
    return {"message": "Device registered"}


@router.post("/biometric/login")
def biometric_login(body: s.BiometricLoginIn, request: Request, db: Session = Depends(get_db)):
    _throttle(request, "bio:" + body.username)
    user = db.query(User).filter(User.username == body.username).first()
    if (not user or not _usable(user) or not user.biometric_hash
            or not hmac.compare_digest(user.biometric_hash, sha256(body.device_key))):
        raise HTTPException(401, "Biometric sign-in failed")
    return _start_session(db, user, request, "login_biometric")
