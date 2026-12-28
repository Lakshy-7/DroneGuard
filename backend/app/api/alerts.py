from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.alerts import engine as alert_engine
from app.core.database import get_db, utcnow
from app.core.deps import any_user, staff
from app.models import Alert, AlertStatus, Camera, DeviceToken, EvidenceFile, Notification, Role, Severity, User
from app.schemas import schemas as s
from app.services import audit, evidence, notifications
from app.services.serialize import page, row

router = APIRouter(prefix="/api", tags=["Alerts and notifications"])


def visible(db: Session, user: User):
    q = db.query(Alert)
    if user.role == Role.VIEWER:
        hidden = db.query(Camera.id).filter(Camera.viewer_allowed.is_(False))
        q = q.filter(or_(Alert.camera_id.is_(None), Alert.camera_id.not_in(hidden)))
    return q


def get_alert(db: Session, alert_id: int, user: User) -> Alert:
    alert = visible(db, user).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(404, "Alert not found")
    return alert


@router.get("/alerts")
def list_alerts(severity: Severity | None = None, status: AlertStatus | None = None, alert_type: str = "",
                search: str = "", date_from: datetime | None = None, date_to: datetime | None = None,
                limit: int = Query(50, le=500), offset: int = Query(0, ge=0),
                user: User = Depends(any_user), db: Session = Depends(get_db)):
    q = visible(db, user)
    if severity:
        q = q.filter(Alert.severity == severity)
    if status:
        q = q.filter(Alert.status == status)
    if alert_type:
        q = q.filter(Alert.alert_type == alert_type)
    if search:
        q = q.filter(or_(Alert.description.contains(search, autoescape=True),
                         Alert.source.contains(search, autoescape=True),
                         Alert.alert_type.contains(search, autoescape=True)))
    if date_from:
        q = q.filter(Alert.created_at >= date_from.replace(tzinfo=None))
    if date_to:
        q = q.filter(Alert.created_at <= date_to.replace(tzinfo=None))
    return page(q.order_by(Alert.id.desc()), limit, offset)


@router.get("/alerts/{alert_id}")
def alert_detail(alert_id: int, user: User = Depends(any_user), db: Session = Depends(get_db)):
    return row(get_alert(db, alert_id, user))


@router.get("/alerts/{alert_id}/evidence")
def alert_evidence(alert_id: int, user: User = Depends(any_user), db: Session = Depends(get_db)):
    alert = get_alert(db, alert_id, user)
    record = db.get(EvidenceFile, alert.evidence_id) if alert.evidence_id else None
    if not record:
        raise HTTPException(404, "No evidence stored for this alert")
    return Response(evidence.load(record), media_type=record.content_type, headers={"Cache-Control": "no-store"})


def _act(db: Session, alert: Alert, action: str, user: User, note: str = "") -> None:
    if alert.status in (AlertStatus.RESOLVED, AlertStatus.FALSE_POSITIVE):
        raise HTTPException(409, f"Alert {alert.id} is already closed")
    if action == "acknowledge":
        if alert.status != AlertStatus.NEW:
            raise HTTPException(409, f"Alert {alert.id} is already acknowledged")
        alert.status, alert.acknowledged_by, alert.acknowledged_at = AlertStatus.ACKNOWLEDGED, user.id, utcnow()
    else:
        alert.status = AlertStatus.RESOLVED if action == "resolve" else AlertStatus.FALSE_POSITIVE
        alert.resolved_by, alert.resolved_at, alert.resolution_note = user.id, utcnow(), note
    audit.record(db, user, f"alert_{action}", "alert", alert.id, note)


@router.post("/alerts/bulk")
def bulk(body: s.BulkAlertIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    done = []
    for alert in db.query(Alert).filter(Alert.id.in_(body.ids)):
        try:
            _act(db, alert, body.action, user)
            done.append(alert)
        except HTTPException:
            continue
    db.commit()
    for alert in done:
        alert_engine.publish(db, alert, "updated")
    return {"updated": len(done), "skipped": len(body.ids) - len(done)}


@router.post("/alerts/{alert_id}/{action}")
def alert_action(alert_id: int, action: str, body: s.AlertActionIn, user: User = Depends(staff),
                 db: Session = Depends(get_db)):
    if action not in ("acknowledge", "resolve", "false_positive"):
        raise HTTPException(404, "Unknown action")
    alert = get_alert(db, alert_id, user)
    _act(db, alert, action, user, body.note)
    db.commit()
    alert_engine.publish(db, alert, "updated")
    return row(alert)


@router.get("/notifications")
def my_notifications(user: User = Depends(any_user), db: Session = Depends(get_db)):
    q = db.query(Notification).filter(Notification.user_id == user.id, Notification.channel == "in_app")
    return {"unread": q.filter(Notification.read.is_(False)).count(), "fcm": notifications.fcm_status(),
            "items": [row(n) for n in q.order_by(Notification.id.desc()).limit(50)]}


@router.post("/notifications/read-all")
def read_all(user: User = Depends(any_user), db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.user_id == user.id).update({"read": True})
    db.commit()
    return {"message": "ok"}


@router.post("/notifications/device-token")
def device_token(body: s.DeviceTokenIn, user: User = Depends(any_user), db: Session = Depends(get_db)):
    record = db.query(DeviceToken).filter(DeviceToken.token == body.token).first() or DeviceToken(token=body.token)
    record.user_id = user.id
    db.add(record)
    db.commit()
    return {"message": "registered", "fcm": notifications.fcm_status()}
