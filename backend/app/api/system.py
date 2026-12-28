"""Dashboard summary, analytics, downloadable reports and system settings."""
import time
from collections import Counter
from datetime import datetime, timedelta

from fastapi import APIRouter, Body, Depends, HTTPException, Response
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.alerts import visible
from app.core.config import settings
from app.core.database import get_db, utcnow
from app.core.deps import admin_only, any_user
from app.models import (Alert, AlertStatus, AuditLog, Camera, Detection, Drone, Incident, IncidentStatus, Role,
                        Severity, TelemetryRecord, User)
from app.services import audit, notifications, reports, settings_service
from app.services.serialize import row

router = APIRouter(prefix="/api", tags=["Dashboard, analytics and settings"])
STARTED = time.monotonic()
ACTIVE = [AlertStatus.NEW, AlertStatus.ACKNOWLEDGED]


@router.get("/dashboard")
def dashboard(user: User = Depends(any_user), db: Session = Depends(get_db)):
    cams = db.query(Camera)
    if user.role == Role.VIEWER:
        cams = cams.filter(Camera.viewer_allowed)
    alerts = visible(db, user)
    activity = db.query(AuditLog).order_by(AuditLog.id.desc())
    if user.role != Role.ADMIN:
        activity = activity.filter(AuditLog.user_id == user.id)
    return {
        "counts": {
            "total_cameras": cams.count(),
            "active_cameras": cams.filter(Camera.status == "online").count(),
            "total_drones": db.query(Drone).count(),
            "online_drones": db.query(Drone).filter(Drone.status == "online").count(),
            "total_detections": db.query(Detection).count(),
            "active_alerts": alerts.filter(Alert.status.in_(ACTIVE)).count(),
            "critical_alerts": alerts.filter(Alert.status.in_(ACTIVE), Alert.severity == Severity.CRITICAL).count(),
            "open_incidents": db.query(Incident).filter(
                Incident.status.in_([IncidentStatus.OPEN, IncidentStatus.INVESTIGATING])).count(),
        },
        "recent_alerts": [row(a) for a in alerts.order_by(Alert.id.desc()).limit(8)],
        "recent_incidents": [row(i) for i in db.query(Incident).order_by(Incident.id.desc()).limit(5)],
        "activity": [row(a) for a in activity.limit(8)],
        "uptime_seconds": int(time.monotonic() - STARTED),
    }


def _analytics(db: Session, days: int, date_from: datetime | None, date_to: datetime | None,
               include_simulated: bool) -> dict:
    end = date_to.replace(tzinfo=None) if date_to else utcnow()
    start = date_from.replace(tzinfo=None) if date_from else end - timedelta(days=days)
    if start > end or (end - start).days > 366:
        raise HTTPException(422, "Choose a date range of at most one year")

    def ranged(model, column):
        q = db.query(model).filter(column >= start, column <= end)
        if not include_simulated and hasattr(model, "is_simulated"):
            q = q.filter(model.is_simulated.is_(False))
        if not include_simulated and hasattr(model, "is_demo"):
            q = q.filter(model.is_demo.is_(False))
        return q

    detections = ranged(Detection, Detection.created_at).all()
    alerts = ranged(Alert, Alert.created_at).all()
    incidents = ranged(Incident, Incident.created_at).all()
    camera_names = dict(db.query(Camera.id, Camera.name))
    drone_names = dict(db.query(Drone.id, Drone.name))
    telemetry = ranged(TelemetryRecord, TelemetryRecord.timestamp)
    telemetry = (telemetry.filter(TelemetryRecord.flight_state.not_in(["landed", "disarmed"]))
                 .with_entities(TelemetryRecord.drone_id, func.count()).group_by(TelemetryRecord.drone_id))

    def pairs(counter):
        return [{"name": str(k), "value": v} for k, v in counter.most_common()]

    days_list = [(start + timedelta(days=i)).date() for i in range((end.date() - start.date()).days + 1)]
    det_day = Counter(d.created_at.date() for d in detections)
    alert_day = Counter(a.created_at.date() for a in alerts)
    crit_day = Counter(a.created_at.date() for a in alerts if a.severity == Severity.CRITICAL)
    bins = Counter(min(int(d.confidence * 10), 9) for d in detections)
    durations = [(i.resolved_at - i.created_at).total_seconds() / 3600 for i in incidents if i.resolved_at]
    return {
        "range": {"from": start.isoformat() + "Z", "to": end.isoformat() + "Z"},
        "includes_simulated": include_simulated,
        "totals": {"detections": len(detections), "alerts": len(alerts), "incidents": len(incidents),
                   "escalated_alerts": sum(a.auto_escalated for a in alerts),
                   "false_positives": sum(a.status == AlertStatus.FALSE_POSITIVE for a in alerts)},
        "detection_types": pairs(Counter(d.detection_type for d in detections)),
        "alert_severity": [{"name": s.value, "value": sum(a.severity == s for a in alerts)} for s in Severity],
        "camera_activity": pairs(Counter(camera_names.get(d.camera_id, "No camera") for d in detections)),
        "drone_activity": [{"name": drone_names.get(i, str(i)), "value": n} for i, n in telemetry],
        "incident_status": [{"name": s.value, "value": sum(i.status == s for i in incidents)}
                            for s in IncidentStatus],
        "trends": [{"date": d.isoformat(), "detections": det_day[d], "alerts": alert_day[d], "critical": crit_day[d]}
                   for d in days_list],
        "confidence_distribution": [{"name": f"{i / 10:.1f}-{(i + 1) / 10:.1f}", "value": bins[i]}
                                    for i in range(10)],
        "resolution": {"resolved": len(durations), "unresolved": len(incidents) - len(durations),
                       "average_hours": round(sum(durations) / len(durations), 2) if durations else None},
    }


@router.get("/analytics")
def analytics(days: int = 30, date_from: datetime | None = None, date_to: datetime | None = None,
              include_simulated: bool = True, _: User = Depends(any_user), db: Session = Depends(get_db)):
    return _analytics(db, max(1, min(days, 366)), date_from, date_to, include_simulated)


@router.get("/analytics/report.{fmt}")
def analytics_report(fmt: str, days: int = 30, date_from: datetime | None = None, date_to: datetime | None = None,
                     include_simulated: bool = True, user: User = Depends(any_user), db: Session = Depends(get_db)):
    if fmt not in ("pdf", "csv"):
        raise HTTPException(404, "Use pdf or csv")
    data = _analytics(db, max(1, min(days, 366)), date_from, date_to, include_simulated)
    groups = [("Totals", [[k, v] for k, v in data["totals"].items()]),
              ("Detection types", [[x["name"], x["value"]] for x in data["detection_types"]]),
              ("Alert severity", [[x["name"], x["value"]] for x in data["alert_severity"]]),
              ("Camera activity", [[x["name"], x["value"]] for x in data["camera_activity"]]),
              ("Drone airborne samples", [[x["name"], x["value"]] for x in data["drone_activity"]]),
              ("Incident status", [[x["name"], x["value"]] for x in data["incident_status"]]),
              ("Resolution", [[k, v] for k, v in data["resolution"].items()]),
              ("Daily detections / alerts", [[t["date"], f"{t['detections']} / {t['alerts']}"]
                                             for t in data["trends"] if t["detections"] or t["alerts"]])]
    title = f"DroneGuard analytics {data['range']['from'][:10]} to {data['range']['to'][:10]}"
    if fmt == "csv":
        body = reports.to_csv(["Section", "Item", "Value"], [[g, *r] for g, rows in groups for r in rows])
        media = "text/csv"
    else:
        note = "Includes sample/simulated records." if include_simulated else "Simulated records excluded."
        body = reports.to_pdf(title, [(g, ["Item", "Value"], rows) for g, rows in groups], note)
        media = "application/pdf"
    audit.record(db, user, "analytics_report", "report", fmt)
    db.commit()
    return Response(body, media_type=media,
                    headers={"Content-Disposition": f'attachment; filename="analytics.{fmt}"'})


@router.get("/settings")
def read_settings(_: User = Depends(any_user), db: Session = Depends(get_db)):
    values = settings_service.get_all(db)
    return {"items": [{"key": k, "value": values[k], "type": d[1].__name__, "min": d[2], "max": d[3],
                       "description": d[4]} for k, d in settings_service.DEFINITIONS.items()],
            "integrations": {"firebase": notifications.fcm_status(),
                             "redis": "configured" if settings.REDIS_URL else "not_configured",
                             "real_drone_commands": settings.ENABLE_REAL_DRONE_COMMANDS,
                             "environment": settings.APP_ENV}}


@router.put("/settings")
def write_settings(changes: dict = Body(...), user: User = Depends(admin_only), db: Session = Depends(get_db)):
    try:
        values = settings_service.update(db, changes)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(422, str(exc))
    audit.record(db, user, "settings_updated", "settings", "", ", ".join(f"{k}={v}" for k, v in changes.items()))
    db.commit()
    return values
