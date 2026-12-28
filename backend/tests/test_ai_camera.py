import time

import cv2
import numpy as np
import pytest

from app.ai import crowd, engine, face, weapon
from app.ai.base import Found
from app.ai.tracker import Tracker
from app.camera.manager import mask_source, validate_source
from app.core.config import settings


def person(x, y=100):
    return Found("person", "person", 0.9, [x, y, x + 40, y + 120])


def test_tracker_keeps_ids():
    tracker = Tracker()
    first = [person(0), person(300)]
    tracker.update(first, 0.0)
    second = [person(305), person(6)]
    tracker.update(second, 0.5)
    assert second[0].track_id == first[1].track_id and second[1].track_id == first[0].track_id


def test_crowd_density():
    near = [person(i * 45) for i in range(8)]
    result = crowd.analyse(near, capacity=10, min_people=5)
    assert result.extra["cluster_size"] == 8 and result.confidence == pytest.approx(0.8)
    assert crowd.analyse([person(i * 600) for i in range(8)], 10, 5) is None


def test_weapon_without_weights_is_reported_not_faked():
    state = weapon.status()
    assert not state["available"] and "compatible trained model" in state["message"]
    cfg = {"person_threshold": 0.4, "weapon_threshold": 0.7, "face_recognition_enabled": False}
    result = engine.analyse(np.zeros((64, 64, 3), np.uint8), cfg, ("weapon", "face"))
    assert result["detections"] == [] and set(result["errors"]) == {"weapon", "face"}


def test_face_matching_needs_an_enrolled_reference():
    a, b = np.array([1.0, 0.0]), np.array([0.0, 1.0])
    assert face.match(a, [], 0.363) is None
    assert face.match(a, [(1, "Someone", "watchlist", b)], 0.363) is None
    assert face.match(a, [(1, "Someone", "watchlist", a)], 0.363)[0][1] == "Someone"


def test_source_validation_and_masking():
    for kind, bad in [("webcam", "x"), ("rtsp", "file:///etc/passwd"), ("file", "../secret.mp4")]:
        with pytest.raises(ValueError):
            validate_source(kind, bad)
    assert mask_source("rtsp", "rtsp://u:p@host:554/a") == "rtsp://***:***@host:554/a"


def test_person_detection_with_real_model():
    """Runs only when Ultralytics and yolov8n.pt are installed."""
    ultralytics = pytest.importorskip("ultralytics")
    from pathlib import Path
    from app.ai import person as detector
    model = Path(__file__).resolve().parents[1] / "models_weights" / "yolov8n.pt"
    if not model.exists():
        pytest.skip("yolov8n.pt not downloaded")
    old, settings.PERSON_MODEL_PATH = settings.PERSON_MODEL_PATH, str(model)
    try:
        image = cv2.imread(str(Path(ultralytics.__file__).parent / "assets" / "bus.jpg"))
        assert len(detector.detect(image, 0.4)) >= 3
    finally:
        settings.PERSON_MODEL_PATH = old


def test_video_camera_goes_online_and_streams(client, admin):
    settings.videos_dir.mkdir(parents=True, exist_ok=True)
    writer = cv2.VideoWriter(str(settings.videos_dir / "t.avi"), cv2.VideoWriter_fourcc(*"MJPG"), 10, (160, 120))
    for i in range(30):
        writer.write(np.full((120, 160, 3), i * 8, np.uint8))
    writer.release()
    cam = client.post("/api/cameras", headers=admin,
                      json={"name": "Vid", "camera_type": "file", "source": "t.avi"}).json()
    offline = client.post("/api/cameras", headers=admin,
                          json={"name": "Gone", "camera_type": "rtsp", "source": "rtsp://127.0.0.1:9/x"}).json()
    client.post(f"/api/cameras/{cam['id']}/start", headers=admin)
    client.post(f"/api/cameras/{offline['id']}/start", headers=admin)
    deadline, states = time.time() + 20, {}
    while time.time() < deadline:
        states = {c["id"]: c["status"] for c in client.get("/api/cameras", headers=admin).json()}
        if states[cam["id"]] == "online" and states[offline["id"]] == "offline":
            break
        time.sleep(0.3)
    assert states == {cam["id"]: "online", offline["id"]: "offline"}
    time.sleep(0.3)
    assert client.get(f"/api/cameras/{cam['id']}/snapshot", headers=admin).content.startswith(b"\xff\xd8")
    assert client.get(f"/api/cameras/{offline['id']}/snapshot", headers=admin).status_code == 503
    assert client.get(f"/api/cameras/{cam['id']}/stream?ticket=bad").status_code == 401
    client.post(f"/api/cameras/{cam['id']}/stop", headers=admin)
    client.post(f"/api/cameras/{offline['id']}/stop", headers=admin)
