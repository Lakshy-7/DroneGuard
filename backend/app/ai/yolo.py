"""Lazy, cached Ultralytics YOLO loading with CPU/GPU selection."""
import threading
from pathlib import Path

from loguru import logger

from app.core.config import settings

_cache: dict[str, object] = {}
_lock = threading.Lock()


class ModelUnavailable(RuntimeError):
    pass


def device() -> str:
    if settings.AI_DEVICE != "auto":
        return settings.AI_DEVICE
    try:
        import torch
        return "cuda" if torch.cuda.is_available() else "cpu"
    except ImportError:
        return "cpu"


def resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else settings.MODELS_DIR / p


def load(path: str, allow_download: bool = False):
    with _lock:
        if path in _cache:
            return _cache[path]
        try:
            from ultralytics import YOLO
        except ImportError:
            raise ModelUnavailable("Ultralytics/PyTorch not installed (pip install -r requirements-ai.txt)")
        target = resolve(path)
        if not target.exists() and not allow_download:
            raise ModelUnavailable(f"Model file not found: {target.name}")
        try:
            settings.MODELS_DIR.mkdir(parents=True, exist_ok=True)
            model = YOLO(str(target))  # official names such as yolov8n.pt are downloaded once
        except Exception as exc:
            raise ModelUnavailable(f"Could not load {target.name}: {type(exc).__name__}")
        _cache[path] = model
        logger.info("Loaded model {} on {}", target.name, device())
        return model


def predict(model, frame, conf: float, classes=None):
    with _lock:  # one inference at a time keeps memory use predictable
        result = model.predict(frame, conf=conf, classes=classes, device=device(), verbose=False)[0]
    names = result.names
    return [(names[int(b.cls)], float(b.conf), [round(float(v), 1) for v in b.xyxy[0]]) for b in result.boxes]
