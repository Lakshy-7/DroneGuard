"""Crowd analysis: DBSCAN clustering of person positions, scaled by apparent height."""
import numpy as np
from sklearn.cluster import DBSCAN

from app.ai.base import Found


def analyse(people: list[Found], capacity: int, min_people: int) -> Found | None:
    """Return the densest gathering, or None. density score = min(1, people / capacity)."""
    if len(people) < min_people:
        return None
    boxes = np.array([p.box for p in people], dtype=float)
    scale = max(float(np.median(boxes[:, 3] - boxes[:, 1])), 1.0)
    centres = np.column_stack([(boxes[:, 0] + boxes[:, 2]) / 2, boxes[:, 3]]) / scale
    labels = DBSCAN(eps=1.2, min_samples=2).fit(centres).labels_
    clusters = [np.where(labels == c)[0] for c in set(labels) if c != -1]
    biggest = max(clusters, key=len, default=np.array([]))
    if len(biggest) < min_people:
        return None
    b = boxes[biggest]
    box = [float(b[:, 0].min()), float(b[:, 1].min()), float(b[:, 2].max()), float(b[:, 3].max())]
    return Found("crowd", f"{len(biggest)} people gathered", min(1.0, len(biggest) / capacity), box,
                 extra={"cluster_size": len(biggest), "total_people": len(people)})
