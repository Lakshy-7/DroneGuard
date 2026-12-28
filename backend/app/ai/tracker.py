"""Multi-object tracker: constant-velocity prediction + IoU matching (Hungarian assignment)."""
import numpy as np
from scipy.optimize import linear_sum_assignment

from app.ai.base import Found


def iou(a, b) -> float:
    x1, y1, x2, y2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


class Track:
    def __init__(self, track_id: int, item: Found, now: float) -> None:
        self.id, self.kind, self.box = track_id, item.detection_type, list(item.box)
        self.velocity = np.zeros(4)
        self.first_seen = self.last_seen = now
        self.anchor = self._centre()
        self.anchor_since = now
        self.path = [self.anchor]
        self.saved = False
        self.flags: set[str] = set()

    def _centre(self):
        return [(self.box[0] + self.box[2]) / 2, (self.box[1] + self.box[3]) / 2]

    def predicted(self, now: float):
        return list(np.array(self.box) + self.velocity * (now - self.last_seen))

    def update(self, box, now: float) -> None:
        dt = max(now - self.last_seen, 1e-3)
        self.velocity = (np.array(box) - np.array(self.box)) / dt
        self.box, self.last_seen = list(box), now
        centre = self._centre()
        self.path = (self.path + [centre])[-30:]
        height = max(self.box[3] - self.box[1], 1.0)
        if np.hypot(centre[0] - self.anchor[0], centre[1] - self.anchor[1]) > height * 0.5:
            self.anchor, self.anchor_since = centre, now

    def speed_in_heights(self) -> float:
        """Speed in body heights per second (independent of camera resolution)."""
        height = max(self.box[3] - self.box[1], 1.0)
        v = self.velocity
        return float(np.hypot((v[0] + v[2]) / 2, (v[1] + v[3]) / 2) / height)


class Tracker:
    def __init__(self, iou_threshold: float = 0.2, max_age: float = 3.0) -> None:
        self.tracks: list[Track] = []
        self.iou_threshold, self.max_age, self._next = iou_threshold, max_age, 1

    def update(self, items: list[Found], now: float) -> list[Track]:
        """Assign item.track_id in place and return the matched track for each item."""
        self.tracks = [t for t in self.tracks if now - t.last_seen <= self.max_age]
        assigned: dict[int, Track] = {}
        if items and self.tracks:
            cost = np.array([[1 - iou(t.predicted(now), i.box) if t.kind == i.detection_type else 2.0
                              for i in items] for t in self.tracks])
            for ti, ii in zip(*linear_sum_assignment(cost)):
                if cost[ti, ii] <= 1 - self.iou_threshold:
                    self.tracks[ti].update(items[ii].box, now)
                    assigned[ii] = self.tracks[ti]
        result = []
        for index, item in enumerate(items):
            track = assigned.get(index)
            if track is None:
                track = Track(self._next, item, now)
                self._next += 1
                self.tracks.append(track)
            item.track_id = track.id
            result.append(track)
        return result
