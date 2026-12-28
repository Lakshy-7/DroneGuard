from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import admin_only, client_ip, staff
from app.core.security import hash_password, password_problem
from app.models import AuditLog, Role, User, UserSession
from app.schemas import schemas as s
from app.services import audit
from app.services.serialize import page, row

router = APIRouter(prefix="/api", tags=["Users and audit"])


def _naive(dt):
    return dt.astimezone(timezone.utc).replace(tzinfo=None) if dt and dt.tzinfo else dt


@router.get("/users")
def list_users(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return [row(u) for u in db.query(User).order_by(User.id)]


@router.get("/users/assignable")
def assignable(_: User = Depends(staff), db: Session = Depends(get_db)):
    return [{"id": u.id, "username": u.username, "role": u.role.value}
            for u in db.query(User).filter(User.is_active, User.role != Role.VIEWER)]


@router.post("/users", status_code=201)
def create_user(body: s.UserCreate, request: Request, admin: User = Depends(admin_only),
                db: Session = Depends(get_db)):
    if problem := password_problem(body.password):
        raise HTTPException(422, problem)
    if db.query(User).filter(User.username == body.username).first():
        raise HTTPException(409, "Username already in use")
    if db.query(User).filter(User.email == body.email).first():
        raise HTTPException(409, "Email already in use")
    user = User(username=body.username, email=body.email, full_name=body.full_name, role=body.role,
                password_hash=hash_password(body.password), must_change_password=True,
                access_expires_at=_naive(body.access_expires_at))
    db.add(user)
    db.flush()
    audit.record(db, admin, "user_created", "user", user.id, user.role.value, client_ip(request))
    db.commit()
    return row(user)


@router.put("/users/{user_id}")
def update_user(user_id: int, body: s.UserUpdate, request: Request, admin: User = Depends(admin_only),
                db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    data = body.model_dump(exclude_unset=True)
    if user.id == admin.id and (data.get("is_active") is False or data.get("role") not in (None, Role.ADMIN)
                                or data.get("access_expires_at") is not None):
        raise HTTPException(400, "You cannot remove your own administrator access")
    if password := data.pop("new_password", None):
        if problem := password_problem(password):
            raise HTTPException(422, problem)
        user.password_hash, user.must_change_password, user.biometric_hash = hash_password(password), True, None
    if data.pop("reset_two_factor", False):
        user.totp_enabled, user.totp_secret, user.recovery_codes = False, None, []
    if data.get("email") and db.query(User).filter(User.email == data["email"], User.id != user.id).first():
        raise HTTPException(409, "Email already in use")
    for key, value in data.items():
        if value is not None or key == "access_expires_at":
            setattr(user, key, _naive(value) if key == "access_expires_at" else value)
    if password or data.get("is_active") is False or "role" in data:
        db.query(UserSession).filter(UserSession.user_id == user.id).update({"revoked": True})
        if user.id == admin.id:
            db.query(UserSession).filter(UserSession.id == request.state.session_id).update({"revoked": False})
    audit.record(db, admin, "user_updated", "user", user.id, ", ".join(data), client_ip(request))
    db.commit()
    return row(user)


@router.delete("/users/{user_id}")
def delete_user(user_id: int, request: Request, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(404, "User not found")
    if user.id == admin.id:
        raise HTTPException(400, "You cannot delete yourself")
    audit.record(db, admin, "user_deleted", "user", user.id, user.username, client_ip(request))
    db.delete(user)
    db.commit()
    return {"message": "Deleted"}


@router.get("/audit-logs")
def audit_logs(action: str = "", username: str = "", limit: int = Query(50, le=500), offset: int = Query(0, ge=0),
               _: User = Depends(admin_only), db: Session = Depends(get_db)):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action.contains(action, autoescape=True))
    if username:
        q = q.filter(AuditLog.username.contains(username, autoescape=True))
    return page(q.order_by(AuditLog.id.desc()), limit, offset)
