from datetime import datetime

from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import admin_only, any_user, client_ip, staff
from app.incidents import service
from app.models import Alert, Detection, EvidenceFile, Incident, IncidentStatus, Role, Severity, User
from app.schemas import schemas as s
from app.services import audit, evidence, reports
from app.services.serialize import page, row
from app.websocket.manager import hub

router = APIRouter(prefix="/api/incidents", tags=["Incidents"])


def get_incident(db: Session, incident_id: int) -> Incident:
    incident = db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(404, "Incident not found")
    return incident


def _publish(incident: Incident, event: str) -> None:
    hub.publish("incidents", event, row(incident), viewer_ok=False)


def _query(db: Session, status, severity, search, assigned_to, date_from, date_to):
    q = db.query(Incident)
    if status:
        q = q.filter(Incident.status == status)
    if severity:
        q = q.filter(Incident.severity == severity)
    if assigned_to:
        q = q.filter(Incident.assigned_to == assigned_to)
    if search:
        q = q.filter(or_(Incident.title.contains(search, autoescape=True),
                         Incident.description.contains(search, autoescape=True)))
    if date_from:
        q = q.filter(Incident.created_at >= date_from.replace(tzinfo=None))
    if date_to:
        q = q.filter(Incident.created_at <= date_to.replace(tzinfo=None))
    return q.order_by(Incident.id.desc())


@router.get("")
def list_incidents(status: IncidentStatus | None = None, severity: Severity | None = None, search: str = "",
                   assigned_to: int | None = None, date_from: datetime | None = None,
                   date_to: datetime | None = None, limit: int = Query(50, le=500), offset: int = Query(0, ge=0),
                   _: User = Depends(any_user), db: Session = Depends(get_db)):
    return page(_query(db, status, severity, search, assigned_to, date_from, date_to), limit, offset)


@router.get("/export.csv")
def export_csv(status: IncidentStatus | None = None, severity: Severity | None = None, search: str = "",
               date_from: datetime | None = None, date_to: datetime | None = None,
               user: User = Depends(any_user), db: Session = Depends(get_db)):
    rows = [[i.id, i.title, i.status.value, i.severity.value, i.assigned_to, i.created_at, i.resolved_at,
             i.closed_at, i.description, "yes" if i.is_demo else "no"]
            for i in _query(db, status, severity, search, None, date_from, date_to)]
    audit.record(db, user, "incidents_exported", "incident", "", f"{len(rows)} rows")
    db.commit()
    return Response(reports.to_csv(["ID", "Title", "Status", "Severity", "Assigned to (user id)", "Created (UTC)",
                                    "Resolved", "Closed", "Description", "Sample data"], rows),
                    media_type="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="incidents.csv"'})


def _detail(db: Session, incident: Incident) -> dict:
    names = {u.id: u.username for u in db.query(User)}
    return row(
        incident,
        assigned_username=names.get(incident.assigned_to),
        events=[row(e, username=names.get(e.user_id, "system")) for e in incident.events],
        alerts=[row(a) for a in db.query(Alert).filter(Alert.incident_id == incident.id)],
        detections=[row(d) for d in db.query(Detection).filter(Detection.incident_id == incident.id)],
        evidence=[row(f) for f in db.query(EvidenceFile).filter(EvidenceFile.incident_id == incident.id)],
    )


@router.get("/{incident_id}")
def incident_detail(incident_id: int, _: User = Depends(any_user), db: Session = Depends(get_db)):
    return _detail(db, get_incident(db, incident_id))


def _assignee(db: Session, user_id: int | None) -> User | None:
    if user_id is None:
        return None
    user = db.get(User, user_id)
    if not user or not user.is_active or user.role == Role.VIEWER:
        raise HTTPException(422, "Incidents can only be assigned to an active operator or administrator")
    return user


def _link(db: Session, incident: Incident, alert_ids: list[int], detection_ids: list[int], user: User) -> None:
    for alert_id in alert_ids:
        alert = db.get(Alert, alert_id)
        if not alert:
            raise HTTPException(422, f"Alert {alert_id} does not exist")
        if alert.incident_id == incident.id:
            continue
        if alert.incident_id:
            raise HTTPException(409, f"Alert {alert_id} already belongs to incident {alert.incident_id}")
        alert.incident_id = incident.id
        service.add_event(db, incident, "alert_linked", f"Linked alert #{alert.id}: {alert.description}",
                          user, alert.id)
        if alert.detection_id:
            detection_ids = [*detection_ids, alert.detection_id]
        record = db.get(EvidenceFile, alert.evidence_id) if alert.evidence_id else None
        if record and record.incident_id is None:
            record.incident_id = incident.id
    for detection_id in dict.fromkeys(detection_ids):
        detection = db.get(Detection, detection_id)
        if not detection:
            raise HTTPException(422, f"Detection {detection_id} does not exist")
        if detection.incident_id != incident.id:
            detection.incident_id = incident.id
            service.add_event(db, incident, "detection_linked",
                              f"Linked detection #{detection.id} ({detection.label})", user)


@router.post("", status_code=201)
def create_incident(body: s.IncidentIn, request: Request, user: User = Depends(staff), db: Session = Depends(get_db)):
    _assignee(db, body.assigned_to)
    incident = Incident(title=body.title, description=body.description, severity=body.severity,
                        assigned_to=body.assigned_to, created_by=user.id)
    db.add(incident)
    db.flush()
    service.add_event(db, incident, "created", "Incident created", user)
    _link(db, incident, body.alert_ids, [], user)
    audit.record(db, user, "incident_created", "incident", incident.id, ip=client_ip(request))
    db.commit()
    _publish(incident, "created")
    db.refresh(incident)
    return _detail(db, incident)


def _change_status(db, incident, status, user):
    try:
        service.change_status(db, incident, status, user)
    except ValueError as exc:
        raise HTTPException(409, str(exc))
    except PermissionError as exc:
        raise HTTPException(403, str(exc))


@router.post("/bulk")
def bulk(body: s.BulkIncidentIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    updated = []
    for incident in db.query(Incident).filter(Incident.id.in_(body.ids)):
        try:
            _change_status(db, incident, body.status, user)
            updated.append(incident)
        except HTTPException:
            continue
    audit.record(db, user, "incident_bulk_status", "incident", "", f"{len(updated)} to {body.status.value}")
    db.commit()
    for incident in updated:
        _publish(incident, "updated")
    return {"updated": len(updated), "skipped": len(body.ids) - len(updated)}


@router.put("/{incident_id}")
def update_incident(incident_id: int, body: s.IncidentUpdate, user: User = Depends(staff),
                    db: Session = Depends(get_db)):
    incident = get_incident(db, incident_id)
    data = body.model_dump(exclude_unset=True)
    status = data.pop("status", None)
    if incident.status == IncidentStatus.CLOSED and data:
        raise HTTPException(409, "Closed incidents are read-only; reopen it first")
    if "assigned_to" in data and data["assigned_to"] != incident.assigned_to:
        assignee = _assignee(db, data["assigned_to"])
        incident.assigned_to = data.pop("assigned_to")
        service.add_event(db, incident, "assigned",
                          f"Assigned to {assignee.username}" if assignee else "Unassigned", user)
    data.pop("assigned_to", None)
    for key, value in data.items():
        if value is not None and getattr(incident, key) != value:
            setattr(incident, key, value)
            service.add_event(db, incident, "edited", f"{key.title()} updated", user)
    if status:
        _change_status(db, incident, status, user)
    audit.record(db, user, "incident_updated", "incident", incident.id)
    db.commit()
    _publish(incident, "updated")
    db.refresh(incident)
    return _detail(db, incident)


def _open_incident(db: Session, incident_id: int) -> Incident:
    incident = get_incident(db, incident_id)
    if incident.status == IncidentStatus.CLOSED:
        raise HTTPException(409, "Closed incidents are read-only; reopen it first")
    return incident


@router.post("/{incident_id}/notes")
def add_note(incident_id: int, body: s.NoteIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    incident = _open_incident(db, incident_id)
    service.add_event(db, incident, "note", body.text, user)
    audit.record(db, user, "incident_note", "incident", incident_id)
    db.commit()
    db.refresh(incident)
    return _detail(db, incident)


@router.post("/{incident_id}/links")
def add_links(incident_id: int, body: s.LinkIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    incident = _open_incident(db, incident_id)
    _link(db, incident, body.alert_ids, body.detection_ids, user)
    audit.record(db, user, "incident_linked", "incident", incident_id)
    db.commit()
    db.refresh(incident)
    return _detail(db, incident)


@router.post("/{incident_id}/evidence", status_code=201)
def upload_evidence(incident_id: int, file: UploadFile = File(...), user: User = Depends(staff),
                    db: Session = Depends(get_db)):
    incident = _open_incident(db, incident_id)
    data = file.file.read(settings.MAX_UPLOAD_MB * 1024 * 1024 + 1)
    try:
        record = evidence.save(db, data, file.filename or "evidence", user.id, incident.id)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    service.add_event(db, incident, "evidence", f"Attached {record.original_name}", user)
    audit.record(db, user, "evidence_uploaded", "evidence", record.id)
    db.commit()
    return row(record)


@router.get("/{incident_id}/evidence/{evidence_id}")
def download_evidence(incident_id: int, evidence_id: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    record = db.get(EvidenceFile, evidence_id)
    if not record or record.incident_id != incident_id:
        raise HTTPException(404, "Evidence not found")
    try:
        data = evidence.load(record)
    except (OSError, ValueError):
        raise HTTPException(410, "Evidence file is missing or failed its integrity check")
    audit.record(db, user, "evidence_accessed", "evidence", evidence_id)
    db.commit()
    return Response(data, media_type=record.content_type, headers={"Cache-Control": "no-store"})


@router.get("/{incident_id}/report.pdf")
def report(incident_id: int, user: User = Depends(any_user), db: Session = Depends(get_db)):
    data = _detail(db, get_incident(db, incident_id))
    sections = [
        ("Summary", ["Field", "Value"], [["Status", data["status"]], ["Severity", data["severity"]],
                                         ["Assigned to", data["assigned_username"] or "-"],
                                         ["Created (UTC)", data["created_at"]],
                                         ["Resolved", data["resolved_at"] or "-"],
                                         ["Description", data["description"]]]),
        ("Linked alerts", ["ID", "Type", "Severity", "Confidence", "Source", "Simulated"],
         [[a["id"], a["alert_type"], a["severity"], a["confidence"], a["source"],
           "YES" if a["is_simulated"] else "no"] for a in data["alerts"]]),
        ("Timeline", ["Time (UTC)", "Type", "By", "Detail"],
         [[e["created_at"], e["event_type"], e["username"], e["description"]] for e in data["events"]]),
        ("Evidence", ["File", "Type", "Bytes", "SHA-256"],
         [[f["original_name"], f["content_type"], f["size_bytes"], f["sha256"]] for f in data["evidence"]]),
    ]
    notes = "AI detections are unverified predictions unless confirmed by an investigator."
    if data["is_demo"] or any(a["is_simulated"] for a in data["alerts"]):
        notes += " THIS REPORT CONTAINS SAMPLE / SIMULATED DATA."
    pdf = reports.to_pdf(f"Incident #{incident_id}: {data['title']}", sections, notes)
    audit.record(db, user, "incident_report", "incident", incident_id)
    db.commit()
    return Response(pdf, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="incident-{incident_id}.pdf"'})


@router.delete("/{incident_id}")
def delete_incident(incident_id: int, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    incident = get_incident(db, incident_id)
    audit.record(db, user, "incident_deleted", "incident", incident_id, incident.title)
    db.delete(incident)
    db.commit()
    return {"message": "Deleted"}
