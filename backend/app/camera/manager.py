"""Camera capture workers: health status, reconnection, AI passes and MJPEG frames."""
import os
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

# Fail fast on unreachable RTSP servers instead of hanging (must be set before cv2 opens a stream).
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp|stimeout;5000000")

import cv2
from loguru import logger

from app.ai import engine, pipeline
from app.core.config import settings
from app.core.crypto import decrypt_text
from app.core.database import session_scope, utcnow
from app.models import Camera
from app.services import settings_service
from app.websocket.manager import hub

VIDEO_SUFFIXES = {".mp4", ".avi", ".mov", ".mkv", ".webm"}


def mask_source(camera_type: str, source: str) -> str:
    """Hide credentials embedded in stream URLs."""
    if camera_type in ("rtsp", "http", "webrtc") and source:
        parts = urlsplit(source)
        if parts.password or parts.username:
            host = parts.hostname or ""
            if parts.port:
                host += f":{parts.port}"
            parts = parts._replace(netloc=f"***:***@{host}")
        if parts.query:
            parts = parts._replace(query="***")
        return urlunsplit(parts)
    return source


def validate_source(camera_type: str, source: str) -> str:
    source = source.strip()
    if camera_type == "webcam":
        if not (source.isdigit() and int(source) < 16):
            raise ValueError("Webcam source must be a device index such as 0")
    elif camera_type in ("rtsp", "http", "webrtc"):
        allowed = {"rtsp": ("rtsp", "rtsps"), "http": ("http", "https"), "webrtc": ("http", "https")}[camera_type]
        parts = urlsplit(source)
        if parts.scheme not in allowed or not parts.hostname:
            raise ValueError(f"{camera_type.upper()} source must be a {' or '.join(allowed)} URL")
    elif camera_type == "file":
        video_path(source)
    elif camera_type == "drone":
        if source and urlsplit(source).scheme not in ("rtsp", "rtsps", "udp", "http", "https"):
            raise ValueError("Drone video source must be an rtsp, udp or http URL")
    else:
        raise ValueError("Unknown camera type")
    return source


def video_path(name: str) -> Path:
    """Only files inside data/sample_videos may be opened."""
    if not name or Path(name).name != name or Path(name).suffix.lower() not in VIDEO_SUFFIXES:
        raise ValueError("Choose a video file name from data/sample_videos")
    path = settings.videos_dir / name
    if not path.is_file():
        raise ValueError(f"Video not found: {name}")
    return path


class Worker(threading.Thread):
    def __init__(self, camera_id: int) -> None:
        super().__init__(daemon=True, name=f"camera-{camera_id}")
        self.camera_id = camera_id
        self.stop_event = threading.Event()
        self.jpeg: bytes | None = None
        self.frame_no = 0
        self._ai_busy = threading.Lock()
        self._overlay: list = []
        self._overlay_at = 0.0

    def _status(self, status: str, message: str = "", **fields) -> None:
        with session_scope() as db:
            cam = db.get(Camera, self.camera_id)
            if not cam:
                self.stop_event.set()
                return
            changed = cam.status != status
            cam.status, cam.status_message = status, message[:255]
            for name, value in fields.items():
                setattr(cam, name, value)
        if changed:
            hub.publish("cameras", "status", {"id": self.camera_id, "status": status, "status_message": message})

    def _ai_pass(self, frame) -> None:
        try:
            with session_scope() as db:
                cam = db.get(Camera, self.camera_id)
                if cam and not self.stop_event.is_set():
                    result = pipeline.process_frame(db, frame, camera=cam)
                    from app.ai.base import Found
                    self._overlay = [Found(d["detection_type"], d["label"], d["confidence"], d["bounding_box"],
                                           d["track_id"]) for d in result["detections"]]
                    self._overlay_at = time.monotonic()
        except Exception:
            logger.exception("AI pass failed for camera {}", self.camera_id)
        finally:
            self._ai_busy.release()

    def run(self) -> None:
        try:
            self._run()
        except Exception as exc:
            logger.exception("Camera worker {} crashed", self.camera_id)
            self._status("error", f"Worker error: {type(exc).__name__}")

    def _run(self) -> None:
        backoff = 2.0
        while not self.stop_event.is_set():
            with session_scope() as db:
                cam = db.get(Camera, self.camera_id)
                if not cam:
                    return
                kind, source = cam.camera_type, decrypt_text(cam.source) if cam.source else ""
            self._status("connecting")
            try:
                target = int(source) if kind == "webcam" else (
                    str(video_path(source)) if kind == "file" else source)
            except ValueError as exc:
                self._status("error", str(exc))
                return
            capture = cv2.VideoCapture(target)
            ok, frame = capture.read() if capture.isOpened() else (False, None)
            if not ok:
                capture.release()
                self.jpeg = None
                self._status("offline", "Cannot open the stream; retrying")
                self.stop_event.wait(backoff)
                backoff = min(backoff * 2, 30)
                continue
            backoff = 2.0
            fps = capture.get(cv2.CAP_PROP_FPS) or 0
            fps = fps if 0 < fps <= 60 else 15
            self._status("online", "Recorded video (looping)" if kind == "file" else "Live",
                         frame_rate=round(fps, 1), resolution=f"{frame.shape[1]}x{frame.shape[0]}",
                         last_seen=utcnow())
            last_ai = last_beat = 0.0
            while ok and not self.stop_event.is_set():
                started = time.monotonic()
                if started - last_beat > 5:
                    last_beat = started
                    with session_scope() as db:
                        cam = db.get(Camera, self.camera_id)
                        if not cam:
                            return
                        cam.last_seen = utcnow()
                        self._ai_enabled = cam.ai_enabled
                        self._interval = settings_service.get_all(db)["inference_interval_seconds"]
                if (getattr(self, "_ai_enabled", False) and started - last_ai >= self._interval
                        and self._ai_busy.acquire(blocking=False)):
                    last_ai = started
                    threading.Thread(target=self._ai_pass, args=(frame.copy(),), daemon=True).start()
                shown = engine.annotate(frame, self._overlay) if started - self._overlay_at < 2.5 else frame
                self.jpeg = engine.encode_jpeg(shown, 70)
                self.frame_no += 1
                self.stop_event.wait(max(0.0, 1 / min(fps, 20) - (time.monotonic() - started)))
                ok, frame = capture.read()
                if not ok and kind == "file":
                    capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    pipeline.reset(f"camera:{self.camera_id}")
                    ok, frame = capture.read()
            capture.release()
            self.jpeg = None
            if not self.stop_event.is_set():
                self._status("offline", "Stream interrupted; reconnecting")
                self.stop_event.wait(backoff)


class CameraManager:
    def __init__(self) -> None:
        self.workers: dict[int, Worker] = {}
        self._lock = threading.Lock()

    def start(self, camera_id: int) -> None:
        with self._lock:
            worker = self.workers.get(camera_id)
            if worker and worker.is_alive():
                return
            self.workers[camera_id] = worker = Worker(camera_id)
            worker.start()

    def stop(self, camera_id: int) -> None:
        with self._lock:
            worker = self.workers.pop(camera_id, None)
        if worker:
            worker.stop_event.set()
            worker.join(timeout=8)
            pipeline.reset(f"camera:{camera_id}")
            worker._status("stopped")

    def stop_all(self) -> None:
        for camera_id in list(self.workers):
            self.stop(camera_id)


cameras = CameraManager()
