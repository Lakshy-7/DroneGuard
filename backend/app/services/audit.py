from sqlalchemy.orm import Session

from app.models import AuditLog, User


def record(db: Session, user: User | None, action: str, resource_type: str = "", resource_id="",
           detail: str = "", ip: str = "", username: str = "") -> None:
    """Add an audit entry to the current transaction (the caller commits)."""
    db.add(AuditLog(user_id=user.id if user else None, username=user.username if user else username[:50],
                    action=action, resource_type=resource_type, resource_id=str(resource_id),
                    detail=detail[:500], ip_address=ip))
