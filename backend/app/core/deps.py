"""Authentication and role-based authorization dependencies (enforced server-side)."""
import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db, utcnow
from app.core.security import decode_token
from app.models import Role, User, UserSession

bearer = HTTPBearer(auto_error=False)


def user_from_access_token(db: Session, token: str) -> tuple[User, int]:
    """Return (user, session id) or raise 401. Revoked sessions stop working immediately."""
    try:
        payload = decode_token(token, "access")
        user_id, sid = int(payload["sub"]), int(payload["sid"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "Invalid or expired token")
    session = db.get(UserSession, sid)
    user = db.get(User, user_id)
    if not user or not user.is_active or not session or session.revoked or session.user_id != user.id:
        raise HTTPException(401, "Session is no longer valid")
    if user.access_expires_at and user.access_expires_at < utcnow():
        raise HTTPException(401, "Account access has expired")
    return user, sid


def current_user(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    if creds is None:
        raise HTTPException(401, "Not authenticated")
    user, sid = user_from_access_token(db, creds.credentials)
    request.state.session_id = sid
    if (settings.is_production and user.must_change_password
            and not request.url.path.startswith("/api/auth/")):
        raise HTTPException(403, "Password change required before using the system")
    return user


def require(*roles: Role):
    def checker(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, "Your role does not permit this action")
        return user
    return checker


any_user = current_user
staff = require(Role.ADMIN, Role.OPERATOR)
admin_only = require(Role.ADMIN)


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"
