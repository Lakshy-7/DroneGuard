"""Runtime-configurable system settings, stored in the database."""
from sqlalchemy.orm import Session

from app.models import Setting

# key: (default, type, minimum, maximum, description)
DEFINITIONS = {
    "weapon_threshold": (0.70, float, 0.05, 1.0, "Minimum confidence for a weapon alert"),
    "face_threshold": (0.85, float, 0.05, 1.0, "Minimum face-detection confidence before matching"),
    "face_match_similarity": (0.363, float, 0.2, 0.9, "Minimum cosine similarity for a watchlist match"),
    "crowd_threshold": (0.75, float, 0.05, 1.0, "Crowd density score that raises an alert"),
    "crowd_capacity": (10, int, 2, 500, "Clustered people that equal density score 1.0"),
    "crowd_min_people": (5, int, 2, 500, "Smallest cluster that counts as a gathering"),
    "person_threshold": (0.40, float, 0.05, 1.0, "Minimum confidence to record a person"),
    "escalation_threshold": (0.90, float, 0.5, 1.0, "Confidence that auto-escalates an alert"),
    "alert_cooldown_seconds": (60, int, 0, 3600, "Repeat alerts within this window are merged"),
    "unacknowledged_escalation_minutes": (10, int, 0, 1440, "Escalate unacknowledged HIGH alerts (0 = off)"),
    "loiter_seconds": (30, int, 5, 3600, "Stationary time flagged as loitering (heuristic)"),
    "face_recognition_enabled": (False, bool, None, None, "Enable consent-based face recognition"),
    "behavior_analysis_enabled": (True, bool, None, None, "Enable loitering / rapid-movement heuristics"),
    "inference_interval_seconds": (1.0, float, 0.2, 30.0, "Delay between AI passes per camera"),
}


def _parse(raw: str, kind: type):
    return raw.lower() == "true" if kind is bool else kind(raw)


def get_all(db: Session) -> dict:
    stored = {s.key: s.value for s in db.query(Setting)}
    return {k: _parse(stored[k], d[1]) if k in stored else d[0] for k, d in DEFINITIONS.items()}


def update(db: Session, changes: dict) -> dict:
    """Validate and store changes. Raises ValueError on a bad key or value."""
    for key, value in changes.items():
        if key not in DEFINITIONS:
            raise ValueError(f"Unknown setting: {key}")
        _, kind, low, high, _ = DEFINITIONS[key]
        if kind is bool:
            if not isinstance(value, bool):
                raise ValueError(f"{key} must be true or false")
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{key} must be a number")
            value = kind(value)
            if not low <= value <= high:
                raise ValueError(f"{key} must be between {low} and {high}")
        row = db.get(Setting, key) or Setting(key=key)
        row.value = str(value)
        db.add(row)
    db.flush()
    return get_all(db)
