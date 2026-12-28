"""Independent inference engine: runs the requested modules on one frame, concurrently."""
import time
from concurrent.futures import ThreadPoolExecutor

import cv2
from loguru import logger

from app.ai import crowd, face, person, weapon
from app.ai.base import Found

MODULES = ("person", "weapon", "face", "crowd")
_pool = ThreadPoolExecutor(max_workers=3, thread_name_prefix="infer")


def module_status() -> dict:
    person_state = person.status()
    return {"person": person_state, "weapon": weapon.status(), "face": face.status(),
            "crowd": person_state, "tracking": {"available": True, "message": "IoU + Hungarian tracker"}}


def analyse(frame, cfg: dict, modules=MODULES, watchlist=None) -> dict:
    """Return detections, per-module errors and measured inference time. Never invents results."""
    started = time.perf_counter()
    jobs = {}
    if "person" in modules or "crowd" in modules:
        jobs["person"] = _pool.submit(person.detect, frame, cfg["person_threshold"])
    if "weapon" in modules:
        jobs["weapon"] = _pool.submit(weapon.detect, frame, cfg["weapon_threshold"])
    if "face" in modules and cfg["face_recognition_enabled"]:
        jobs["face"] = _pool.submit(face.detect, frame, watchlist or [], cfg["face_threshold"],
                                    cfg["face_match_similarity"])
    found: list[Found] = []
    errors: dict[str, str] = {}
    for name, job in jobs.items():
        try:
            found += job.result()
        except (person.yolo.ModelUnavailable, face.FaceUnavailable) as exc:
            errors[name] = str(exc)
        except Exception as exc:
            logger.exception("Inference failed in {}", name)
            errors[name] = f"Inference error: {type(exc).__name__}"
    if "face" in modules and not cfg["face_recognition_enabled"]:
        errors["face"] = "Face recognition is disabled in System Settings"
    if "crowd" in modules:
        gathering = crowd.analyse([f for f in found if f.detection_type == "person"],
                                  cfg["crowd_capacity"], cfg["crowd_min_people"])
        if gathering:
            found.append(gathering)
    return {"detections": found, "errors": errors,
            "inference_ms": round((time.perf_counter() - started) * 1000, 1)}


def annotate(frame, detections: list[Found]):
    out = frame.copy()
    colours = {"weapon": (0, 0, 255), "face_match": (0, 140, 255), "crowd": (0, 215, 255),
               "face": (255, 200, 0), "person": (0, 220, 120)}
    for d in detections:
        if not d.box:
            continue
        x1, y1, x2, y2 = (int(v) for v in d.box)
        colour = colours.get(d.detection_type, (255, 255, 255))
        tag = f"{d.label} {d.confidence:.2f}" + (f" #{d.track_id}" if d.track_id else "")
        cv2.rectangle(out, (x1, y1), (x2, y2), colour, 2)
        cv2.putText(out, tag, (x1, max(14, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, colour, 1, cv2.LINE_AA)
    return out


def encode_jpeg(frame, quality: int = 80) -> bytes:
    ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise ValueError("Could not encode frame")
    return buf.tobytes()
