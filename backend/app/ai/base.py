"""Shared types for detection modules."""
from dataclasses import dataclass, field


@dataclass
class Found:
    detection_type: str          # person | weapon | face | face_match | crowd
    label: str
    confidence: float
    box: list[float] | None = None  # x1, y1, x2, y2
    track_id: int | None = None
    extra: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {"detection_type": self.detection_type, "label": self.label,
                "confidence": round(self.confidence, 4), "bounding_box": self.box,
                "track_id": self.track_id, "extra": self.extra}
