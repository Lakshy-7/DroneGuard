"""Incident lifecycle rules and timeline events."""
from sqlalchemy.orm import Session

from app.core.database import utcnow
from app.models import Incident, IncidentEvent, IncidentStatus as S, Role, User

TRANSITIONS = {
    S.OPEN: {S.INVESTIGATING, S.RESOLVED},
    S.INVESTIGATING: {S.OPEN, S.RESOLVED},
    S.RESOLVED: {S.INVESTIGATING, S.CLOSED},
    S.CLOSED: {S.OPEN},  # reopening is administrator-only
}


def add_event(db: Session, incident: Incident, event_type: str, description: str,
              user: User | None, alert_id: int | None = None) -> IncidentEvent:
    event = IncidentEvent(incident_id=incident.id, event_type=event_type, description=description,
                          user_id=user.id if user else None, linked_alert_id=alert_id)
    incident.updated_at = utcnow()
    db.add(event)
    return event


def change_status(db: Session, incident: Incident, new: S, user: User) -> None:
    old = incident.status
    if new == old:
        return
    if new not in TRANSITIONS[old]:
        raise ValueError(f"Cannot move an incident from {old.value} to {new.value}")
    if old == S.CLOSED and user.role != Role.ADMIN:
        raise PermissionError("Only an administrator can reopen a closed incident")
    incident.status = new
    if new == S.RESOLVED:
        incident.resolved_at = utcnow()
    elif new in (S.OPEN, S.INVESTIGATING):
        incident.resolved_at = incident.closed_at = None
    if new == S.CLOSED:
        incident.closed_at = utcnow()
    add_event(db, incident, "status", f"Status changed from {old.value} to {new.value}", user)
