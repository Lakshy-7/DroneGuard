"""Person detection with a COCO-pretrained YOLOv8 model (class 0)."""
from app.ai import yolo
from app.ai.base import Found
from app.core.config import settings


def status() -> dict:
    try:
        yolo.load(settings.PERSON_MODEL_PATH, allow_download=True)
        return {"available": True, "message": f"{yolo.resolve(settings.PERSON_MODEL_PATH).name} on {yolo.device()}"}
    except yolo.ModelUnavailable as exc:
        return {"available": False, "message": str(exc)}


def detect(frame, threshold: float) -> list[Found]:
    model = yolo.load(settings.PERSON_MODEL_PATH, allow_download=True)
    return [Found("person", "person", conf, box) for _, conf, box in yolo.predict(model, frame, threshold, [0])]
