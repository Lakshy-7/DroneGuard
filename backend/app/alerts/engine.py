"""Rule-based alert engine: thresholds, severity, de-duplication and escalation.

Every alert starts as NEW (unverified). A model prediction is never treated as a confirmed
incident; a person must acknowledge, dismiss or escalate it."""
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.database import utcnow
from app.models import Alert, AlertStatus, Camera, Detection, Severity
from app.services import notifications, settings_service
from app.services.serialize import row
from app.websocket.manager import hub

ORDER = [Severity.LOW, Severity.MEDIUM, Severity.HIGH, Severity.CRITICAL]
BASE_SEVERITY = {"weapon": Severity.HIGH, "face_match": Severity.HIGH, "crowd": Severity.MEDIUM,
                 "intrusion": Severity.MEDIUM, "loitering": Severity.LOW, "rapid_movement": Severity.LOW,
                 "drone_battery": Severity.HIGH, "camera_offline": Severity.LOW}
THRESHOLD_KEY = {"weapon": "weapon_threshold", "face_match": "face_threshold", "crowd": "crowd_threshold",
                 "intrusion": "person_threshold"}
NO_ESCALATION = {"intrusion", "loitering", "rapid_movement", "drone_battery", "camera_offline"}


def bump(severity: Severity) -> Severity:
    return ORDER[min(ORDER.index(severity) + 1, len(ORDER) - 1)]


def classify(alert_type: str, confidence: float | None, cfg: dict) -> tuple[Severity, bool] | None:
    """Return (severity, auto_escalated), or None when the result is below its threshold."""
    key = THRESHOLD_KEY.get(alert_type)
    if key and confidence is not None and confidence < cfg[key]:
        return None
    severity = BASE_SEVERITY.get(alert_type, Severity.LOW)
    escalate = (alert_type not in NO_ESCALATION and confidence is not None
                and confidence >= cfg["escalation_threshold"])
    return (bump(severity) if escalate else severity), escalate


def publish(db: Session, alert: Alert, event: str) -> None:
    camera = db.get(Camera, alert.camera_id) if alert.camera_id else None
    hub.publish("alerts", event, row(alert), viewer_ok=camera is None or camera.viewer_allowed)


def raise_alert(db: Session, *, alert_type: str, source: str, description: str,
                confidence: float | None = None, camera_id: int | None = None, drone_id: int | None = None,
                detection: Detection | None = None, evidence_id: int | None = None,
                simulated: bool = False) -> Alert | None:
    """Create (or merge) an alert, then commit and broadcast it."""
    cfg = settings_service.get_all(db)
    result = classify(alert_type, confidence, cfg)
    if result is None:
        return None
    severity, escalated = result

    since = utcnow() - timedelta(seconds=cfg["alert_cooldown_seconds"])
    existing = (db.query(Alert).filter(
        Alert.alert_type == alert_type, Alert.source == source, Alert.is_simulated == simulated,
        Alert.status.in_([AlertStatus.NEW, AlertStatus.ACKNOWLEDGED]), Alert.updated_at >= since)
        .order_by(Alert.id.desc()).first())
    if existing and cfg["alert_cooldown_seconds"] > 0:
        existing.occurrence_count += 1
        if confidence is not None and confidence > (existing.confidence or 0):
            existing.confidence = confidence
        if ORDER.index(severity) > ORDER.index(existing.severity):
            existing.severity, existing.auto_escalated = severity, escalated or existing.auto_escalated
        existing.updated_at = utcnow()
        db.commit()
        publish(db, existing, "updated")
        return existing

    alert = Alert(alert_type=alert_type, source=source, description=description, severity=severity,
                  auto_escalated=escalated, confidence=confidence, camera_id=camera_id, drone_id=drone_id,
                  detection_id=detection.id if detection else None, evidence_id=evidence_id,
                  is_simulated=simulated)
    db.add(alert)
    db.flush()
    if ORDER.index(severity) >= ORDER.index(Severity.HIGH):
        notifications.notify_alert(db, alert)
    db.commit()
    publish(db, alert, "created")
    return alert


def escalate_stale(db: Session) -> int:
    """Raise HIGH alerts nobody acknowledged within the configured time to CRITICAL."""
    minutes = settings_service.get_all(db)["unacknowledged_escalation_minutes"]
    if not minutes:
        return 0
    cutoff = utcnow() - timedelta(minutes=minutes)
    stale = db.query(Alert).filter(Alert.status == AlertStatus.NEW, Alert.severity == Severity.HIGH,
                                   Alert.created_at < cutoff).all()
    for alert in stale:
        alert.severity, alert.auto_escalated = Severity.CRITICAL, True
        notifications.notify_alert(db, alert)
    db.commit()
    for alert in stale:
        publish(db, alert, "updated")
    return len(stale)
