"""Detections, on-demand frame analysis, face enrollment and the labelled demo scenarios."""
import base64

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy.orm import Session

from app.ai import engine, face, pipeline
from app.alerts import engine as alert_engine
from app.core.config import settings
from app.core.crypto import encrypt_bytes
from app.core.database import get_db
from app.core.deps import admin_only, staff, any_user
from app.models import Camera, Detection, FaceEnrollment, Role, User
from app.schemas import schemas as s
from app.services import audit, settings_service
from app.services.serialize import page, row
from app.websocket.manager import hub

router = APIRouter(prefix="/api", tags=["AI detection"])


def _image(upload: UploadFile):
    data = upload.file.read(15 * 1024 * 1024 + 1)
    if len(data) > 15 * 1024 * 1024:
        raise HTTPException(413, "Image exceeds 15 MB")
    frame = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        raise HTTPException(422, "Not a readable image")
    return frame


@router.get("/ai/status")
def ai_status(_: User = Depends(any_user), db: Session = Depends(get_db)):
    cfg = settings_service.get_all(db)
    status = engine.module_status()
    status["face"]["enabled"] = cfg["face_recognition_enabled"]
    return status


@router.post("/ai/analyze")
def analyze(file: UploadFile = File(...), camera_id: int | None = Form(None),
            modules: str = Form("person,weapon,face,crowd"), user: User = Depends(staff),
            db: Session = Depends(get_db)):
    """Analyse one image (upload or browser-webcam frame) and store the results."""
    wanted = tuple(m for m in modules.split(",") if m in engine.MODULES)
    if not wanted:
        raise HTTPException(422, "Choose at least one module")
    camera = db.get(Camera, camera_id) if camera_id else None
    if camera_id and not camera:
        raise HTTPException(404, "Camera not found")
    key = f"camera:{camera_id}" if camera else f"user:{user.id}"
    if not camera:
        pipeline.reset(key)  # independent uploads are not one video sequence
    result = pipeline.process_frame(db, _image(file), camera=camera, modules=wanted, key=key,
                                    source_name=None if camera else f"Upload by {user.username}")
    annotated = engine.encode_jpeg(result.pop("annotated"))
    result["annotated_image"] = "data:image/jpeg;base64," + base64.b64encode(annotated).decode()
    return result


@router.get("/detections")
def list_detections(detection_type: str = "", camera_id: int | None = None, limit: int = Query(50, le=500),
                    offset: int = Query(0, ge=0), user: User = Depends(staff), db: Session = Depends(get_db)):
    q = db.query(Detection)
    if detection_type:
        q = q.filter(Detection.detection_type == detection_type)
    if camera_id:
        q = q.filter(Detection.camera_id == camera_id)
    return page(q.order_by(Detection.id.desc()), limit, offset)


@router.post("/demo/scenario", status_code=201)
def demo_scenario(body: s.ManualAlertIn, user: User = Depends(staff), db: Session = Depends(get_db)):
    """Create a clearly marked SIMULATED detection + alert. No model is involved."""
    if settings.is_production:
        raise HTTPException(403, "Demo scenarios are disabled in production")
    camera = db.get(Camera, body.camera_id) if body.camera_id else None
    label = {"weapon": "simulated weapon", "face_match": "simulated watchlist person",
             "crowd": "simulated gathering", "intrusion": "simulated intruder"}[body.scenario]
    detection = Detection(camera_id=camera.id if camera else None, label=label, confidence=body.confidence,
                          detection_type="person" if body.scenario == "intrusion" else body.scenario,
                          bounding_box=None, extra={"demo": True}, is_simulated=True)
    db.add(detection)
    audit.record(db, user, "demo_scenario", "detection", "", body.scenario)
    db.commit()
    hub.publish("detections", "created", row(detection), viewer_ok=False)
    alert = alert_engine.raise_alert(
        db, alert_type=body.scenario, source=camera.name if camera else "Demo generator",
        description=f"SIMULATED {body.scenario.replace('_', ' ')} scenario (no model involved).",
        confidence=body.confidence, camera_id=detection.camera_id, detection=detection, simulated=True)
    return {"detection": row(detection), "alert": row(alert) if alert else None,
            "message": "Alert created" if alert else "Confidence is below the alert threshold"}


def _face_enabled(db: Session) -> None:
    if not settings_service.get_all(db)["face_recognition_enabled"]:
        raise HTTPException(403, "Face recognition is disabled in System Settings")


@router.get("/faces")
def list_faces(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return [row(f) for f in db.query(FaceEnrollment).order_by(FaceEnrollment.id.desc())]


@router.post("/faces", status_code=201)
def enroll_face(person_name: str = Form(..., min_length=2, max_length=120),
                consent_reference: str = Form(..., min_length=3, max_length=200),
                category: str = Form("watchlist", pattern="^(watchlist|authorized)$"),
                consent_confirmed: bool = Form(...), file: UploadFile = File(...),
                user: User = Depends(admin_only), db: Session = Depends(get_db)):
    _face_enabled(db)
    if not consent_confirmed:
        raise HTTPException(422, "Confirm that consent or legal authority exists")
    try:
        faces = face.analyse(_image(file))
    except face.FaceUnavailable as exc:
        raise HTTPException(503, str(exc))
    if len(faces) != 1:
        raise HTTPException(422, f"The reference photo must show exactly one face (found {len(faces)})")
    record = FaceEnrollment(person_name=person_name, category=category, consent_reference=consent_reference,
                            embedding=encrypt_bytes(faces[0][2].tobytes()), enrolled_by=user.id)
    db.add(record)
    db.flush()
    audit.record(db, user, "face_enrolled", "face", record.id, f"{category}; consent {consent_reference}")
    db.commit()
    return row(record)


@router.post("/faces/{face_id}/toggle")
def toggle_face(face_id: int, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    record = db.get(FaceEnrollment, face_id)
    if not record:
        raise HTTPException(404, "Enrollment not found")
    record.is_active = not record.is_active
    audit.record(db, user, "face_toggled", "face", face_id, str(record.is_active))
    db.commit()
    return row(record)


@router.delete("/faces/{face_id}")
def delete_face(face_id: int, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    record = db.get(FaceEnrollment, face_id)
    if not record:
        raise HTTPException(404, "Enrollment not found")
    db.delete(record)
    audit.record(db, user, "face_deleted", "face", face_id)
    db.commit()
    return {"message": "Enrollment and embedding deleted"}
