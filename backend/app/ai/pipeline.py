"""Turns engine output into stored detections, evidence and alerts."""
import threading
import time

import numpy as np
from sqlalchemy.orm import Session

from app.ai import behavior, engine
from app.ai.tracker import Tracker
from app.alerts import engine as alert_engine
from app.core.crypto import decrypt_bytes
from app.models import Camera, Detection, FaceEnrollment
from app.services import evidence, settings_service
from app.services.serialize import row
from app.websocket.manager import hub

PERSIST_EVERY = 15.0  # seconds between stored rows for a continuing event
_trackers: dict[str, Tracker] = {}
_last_saved: dict[tuple, float] = {}
_lock = threading.Lock()


def load_watchlist(db: Session):
    return [(e.id, e.person_name, e.category, np.frombuffer(decrypt_bytes(e.embedding), dtype=np.float32))
            for e in db.query(FaceEnrollment).filter(FaceEnrollment.is_active)]


def reset(key: str) -> None:
    with _lock:
        _trackers.pop(key, None)
        for saved in [k for k in _last_saved if k[0] == key]:
            _last_saved.pop(saved, None)


def process_frame(db: Session, frame, *, camera: Camera | None, modules=engine.MODULES,
                  key: str | None = None, source_name: str | None = None) -> dict:
    """Analyse one frame and persist what matters. Commits the session."""
    cfg = settings_service.get_all(db)
    watchlist = load_watchlist(db) if "face" in modules and cfg["face_recognition_enabled"] else []
    result = engine.analyse(frame, cfg, modules, watchlist)
    found = result["detections"]
    now = time.monotonic()
    camera_id = camera.id if camera else None
    key = key or f"camera:{camera_id}"
    source = source_name or (camera.name if camera else "Uploaded media")

    with _lock:
        tracker = _trackers.setdefault(key, Tracker())
        trackable = [f for f in found if f.detection_type in ("person", "face", "face_match", "weapon")]
        tracks = tracker.update(trackable, now)
        by_id = {t.id: t for t in tracks}

    behaviours = (behavior.analyse(tracks, now, cfg["loiter_seconds"])
                  if cfg["behavior_analysis_enabled"] else [])
    annotated = engine.annotate(frame, found)
    frame_record = None

    def frame_evidence() -> int:
        nonlocal frame_record
        if frame_record is None:
            frame_record = evidence.save(db, engine.encode_jpeg(annotated), f"frame-{source}.jpg")
        return frame_record.id

    saved: list[tuple] = []
    for item in found:
        identity = (key, item.detection_type, item.track_id if item.track_id is not None else item.label)
        if now - _last_saved.get(identity, -1e9) < PERSIST_EVERY:
            continue
        _last_saved[identity] = now
        important = item.detection_type in ("weapon", "face_match", "crowd")
        extra = dict(item.extra)
        track = by_id.get(item.track_id)
        if track:
            extra.update(tracked_seconds=round(now - track.first_seen, 1),
                         path=[[round(x), round(y)] for x, y in track.path[-10:]])
        detection = Detection(camera_id=camera_id, detection_type=item.detection_type, label=item.label,
                              confidence=item.confidence, bounding_box=item.box, track_id=item.track_id,
                              extra=extra, frame_evidence_id=frame_evidence() if important else None)
        db.add(detection)
        db.flush()
        saved.append((item, detection))
    db.commit()
    for _, detection in saved:
        hub.publish("detections", "created", row(detection), viewer_ok=False)

    alerts = []
    for item, detection in saved:
        kind = item.detection_type
        if kind == "person" and camera is not None and camera.restricted_zone:
            kind = "intrusion"
        if kind not in ("weapon", "face_match", "crowd", "intrusion"):
            continue
        text = {"weapon": f"Possible {item.label} detected. Human review required.",
                "face_match": f"Possible watchlist match: {item.label}. Human review required.",
                "crowd": f"{item.label} (density score {item.confidence:.2f}).",
                "intrusion": "Person detected in a restricted zone."}[kind]
        alert = alert_engine.raise_alert(
            db, alert_type=kind, source=source, description=text, confidence=item.confidence,
            camera_id=camera_id, detection=detection,
            evidence_id=detection.frame_evidence_id or frame_evidence())
        if alert:
            alerts.append(alert)
    for kind, track in behaviours:
        alert = alert_engine.raise_alert(
            db, alert_type=kind, source=source, camera_id=camera_id, evidence_id=frame_evidence(),
            description=f"Heuristic: {kind.replace('_', ' ')} by tracked person #{track.id}.")
        if alert:
            alerts.append(alert)
    db.commit()
    return {"detections": [f.to_dict() for f in found], "errors": result["errors"],
            "inference_ms": result["inference_ms"], "stored": len(saved),
            "alerts": [row(a) for a in alerts], "annotated": annotated}
