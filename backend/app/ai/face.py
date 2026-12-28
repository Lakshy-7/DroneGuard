"""Optional, consent-based face recognition: OpenCV YuNet detector + SFace 128-d embeddings.

Unknown faces are reported only as "unknown face"; no identity is ever inferred without an
enrolled reference."""
import threading

import cv2
import numpy as np

from app.ai.base import Found
from app.core.config import settings

DETECTOR = "face_detection_yunet_2023mar.onnx"
RECOGNIZER = "face_recognition_sface_2021dec.onnx"
_lock = threading.Lock()
_models = None


class FaceUnavailable(RuntimeError):
    pass


def _load():
    global _models
    if _models is None:
        det, rec = settings.MODELS_DIR / DETECTOR, settings.MODELS_DIR / RECOGNIZER
        if not det.exists() or not rec.exists():
            raise FaceUnavailable("Face models not installed (manual step, see docs/AI_MODELS.md)")
        try:
            _models = (cv2.FaceDetectorYN.create(str(det), "", (320, 320), 0.6),
                       cv2.FaceRecognizerSF.create(str(rec), ""))
        except cv2.error:
            raise FaceUnavailable("Face model files are damaged; download them again")
    return _models


def status() -> dict:
    try:
        with _lock:
            _load()
        return {"available": True, "message": "YuNet + SFace (OpenCV Zoo)"}
    except FaceUnavailable as exc:
        return {"available": False, "message": str(exc)}


def analyse(frame) -> list[tuple[list[float], float, np.ndarray]]:
    """Return (box, detection score, unit-length embedding) for each face."""
    with _lock:
        detector, recognizer = _load()
        h, w = frame.shape[:2]
        detector.setInputSize((w, h))
        _, faces = detector.detect(frame)
        out = []
        for face in faces if faces is not None else []:
            x, y, bw, bh = face[:4]
            vec = recognizer.feature(recognizer.alignCrop(frame, face)).flatten().astype(np.float32)
            vec /= np.linalg.norm(vec) or 1.0
            out.append(([float(x), float(y), float(x + bw), float(y + bh)], float(face[-1]), vec))
        return out


def match(vec: np.ndarray, watchlist: list[tuple[int, str, str, np.ndarray]], min_similarity: float):
    """watchlist: (id, name, category, unit embedding). Return best entry and score, or None."""
    best = max(((entry, float(np.dot(vec, entry[3]))) for entry in watchlist),
               key=lambda item: item[1], default=None)
    return best if best and best[1] >= min_similarity else None


def detect(frame, watchlist, threshold: float, min_similarity: float) -> list[Found]:
    found = []
    for box, score, vec in analyse(frame):
        hit = match(vec, watchlist, min_similarity) if score >= threshold else None
        if hit:
            (enrol_id, name, category, _), similarity = hit
            found.append(Found("face_match" if category == "watchlist" else "face", name, score, box,
                               extra={"enrollment_id": enrol_id, "similarity": round(similarity, 3),
                                      "category": category}))
        else:
            found.append(Found("face", "unknown face", score, box))
    return found
