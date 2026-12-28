"""Rule-based behaviour heuristics over tracks. These are not a trained anomaly model."""
from app.ai.tracker import Track

RAPID_HEIGHTS_PER_SECOND = 2.0


def analyse(tracks: list[Track], now: float, loiter_seconds: int) -> list[tuple[str, Track]]:
    events = []
    for track in tracks:
        if track.kind != "person":
            continue
        if now - track.anchor_since >= loiter_seconds and "loitering" not in track.flags:
            track.flags.add("loitering")
            events.append(("loitering", track))
        if (len(track.path) >= 3 and track.speed_in_heights() > RAPID_HEIGHTS_PER_SECOND
                and "rapid_movement" not in track.flags):
            track.flags.add("rapid_movement")
            events.append(("rapid_movement", track))
    return events
