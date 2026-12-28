"""In-app notifications, plus Firebase Cloud Messaging when credentials are configured."""
from loguru import logger
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models import Alert, DeviceToken, Notification, Role, User

_firebase = None


def fcm_status() -> str:
    """'not_configured', 'unavailable' or 'configured' (configured does not prove delivery)."""
    global _firebase
    if not settings.FIREBASE_CREDENTIALS_FILE:
        return "not_configured"
    if _firebase is None:
        try:
            import firebase_admin
            from firebase_admin import credentials
            _firebase = firebase_admin.initialize_app(
                credentials.Certificate(settings.FIREBASE_CREDENTIALS_FILE))
        except Exception as exc:
            logger.warning("Firebase unavailable: {}", type(exc).__name__)
            return "unavailable"
    return "configured"


def _push(tokens: list[str], title: str, body: str) -> str:
    from firebase_admin import messaging
    try:
        result = messaging.send_each_for_multicast(messaging.MulticastMessage(
            tokens=tokens, notification=messaging.Notification(title=title, body=body)))
        return "sent" if result.success_count else "failed"
    except Exception as exc:
        logger.warning("FCM send failed: {}", type(exc).__name__)
        return "failed"


def notify_alert(db: Session, alert: Alert) -> None:
    title = f"{alert.severity.value} alert: {alert.alert_type.replace('_', ' ')}"
    if alert.is_simulated:
        title = "[SIMULATED] " + title
    body = f"{alert.source}: {alert.description}"[:500]
    use_fcm = fcm_status() == "configured"
    for user in db.query(User).filter(User.is_active, User.role.in_([Role.ADMIN, Role.OPERATOR])):
        db.add(Notification(user_id=user.id, alert_id=alert.id, title=title, body=body))
        if use_fcm:
            tokens = [t.token for t in db.query(DeviceToken).filter_by(user_id=user.id)]
            if tokens:
                db.add(Notification(user_id=user.id, alert_id=alert.id, title=title, body=body,
                                    channel="fcm", delivery_status=_push(tokens, title, body)))
