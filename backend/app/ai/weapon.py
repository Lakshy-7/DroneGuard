"""Weapon detection. Requires custom-trained weights: the COCO models cannot detect firearms."""
from app.ai import yolo
from app.ai.base import Found
from app.core.config import settings

WEAPON_WORDS = ("gun", "pistol", "rifle", "firearm", "weapon", "knife", "handgun", "shotgun", "grenade")
NEEDS_MODEL = ("Weapon detection requires a compatible trained model. Set WEAPON_MODEL_PATH to YOLO "
               "weights whose classes include weapons. Standard COCO weights are not suitable.")


def _is_weapon(name: str) -> bool:
    return any(w in name.lower() for w in WEAPON_WORDS)


def _model():
    if not settings.WEAPON_MODEL_PATH:
        raise yolo.ModelUnavailable(NEEDS_MODEL)
    model = yolo.load(settings.WEAPON_MODEL_PATH)
    names = list(model.names.values())
    # COCO contains "knife" among 80 everyday classes, so reject it explicitly.
    if (len(names) == 80 and "toothbrush" in names) or not any(_is_weapon(n) for n in names):
        raise yolo.ModelUnavailable("The configured model is not a weapon model. " + NEEDS_MODEL)
    return model


def status() -> dict:
    try:
        model = _model()
        return {"available": True, "message": "Classes: " + ", ".join(
            n for n in model.names.values() if _is_weapon(n))}
    except yolo.ModelUnavailable as exc:
        return {"available": False, "message": str(exc)}


def detect(frame, threshold: float) -> list[Found]:
    model = _model()
    return [Found("weapon", name, conf, box)
            for name, conf, box in yolo.predict(model, frame, threshold) if _is_weapon(name)]
