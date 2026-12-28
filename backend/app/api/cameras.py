import asyncio
from datetime import timedelta
from pathlib import Path

import jwt
from fastapi import APIRouter, Depends, File, HTTPException, Query, Request, Response, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.camera.manager import VIDEO_SUFFIXES, cameras, mask_source, validate_source
from app.core.config import settings
from app.core.crypto import decrypt_text, encrypt_text
from app.core.database import SessionLocal, get_db
from app.core.deps import admin_only, any_user, client_ip, staff
from app.core.security import create_token, decode_token
from app.models import Camera, Role, User, UserSession
from app.schemas import schemas as s
from app.services import audit
from app.services.serialize import row

router = APIRouter(prefix="/api/cameras", tags=["Cameras"])


def view(camera: Camera, user: User) -> dict:
    extra = {"running": camera.id in cameras.workers}
    source = decrypt_text(camera.source) if camera.source else ""
    if user.role == Role.ADMIN:
        extra["source_masked"] = mask_source(camera.camera_type, source)
    if camera.camera_type == "webrtc":  # the browser needs the WHEP endpoint to play it
        extra["whep_url"] = source
    return row(camera, **extra)


def get_camera(db: Session, camera_id: int, user: User) -> Camera:
    camera = db.get(Camera, camera_id)
    if not camera or (user.role == Role.VIEWER and not camera.viewer_allowed):
        raise HTTPException(404, "Camera not found")
    return camera


@router.get("")
def list_cameras(user: User = Depends(any_user), db: Session = Depends(get_db)):
    q = db.query(Camera).order_by(Camera.id)
    if user.role == Role.VIEWER:
        q = q.filter(Camera.viewer_allowed)
    return [view(c, user) for c in q]


@router.get("/videos")
def list_videos(_: User = Depends(staff)):
    folder = settings.videos_dir
    return sorted(p.name for p in folder.glob("*") if p.suffix.lower() in VIDEO_SUFFIXES) if folder.exists() else []


@router.post("/videos", status_code=201)
def upload_video(file: UploadFile = File(...), user: User = Depends(admin_only), db: Session = Depends(get_db)):
    name = "".join(c for c in Path(file.filename or "").name if c.isalnum() or c in "._- ")
    if Path(name).suffix.lower() not in VIDEO_SUFFIXES or name.startswith("."):
        raise HTTPException(422, "Upload an mp4, avi, mov, mkv or webm file")
    settings.videos_dir.mkdir(parents=True, exist_ok=True)
    target = settings.videos_dir / name
    if target.exists():
        raise HTTPException(409, "A video with this name already exists")
    size = 0
    with target.open("wb") as out:
        while chunk := file.file.read(1024 * 1024):
            size += len(chunk)
            if size > settings.MAX_UPLOAD_MB * 1024 * 1024:
                out.close()
                target.unlink()
                raise HTTPException(413, f"File exceeds {settings.MAX_UPLOAD_MB} MB")
            out.write(chunk)
    audit.record(db, user, "video_uploaded", "video", name)
    db.commit()
    return {"name": name, "size_bytes": size}


def _apply(camera: Camera, body: s.CameraIn, db: Session) -> None:
    if db.query(Camera).filter(Camera.name == body.name, Camera.id != camera.id).first():
        raise HTTPException(409, "A camera with this name already exists")
    if body.source is None and camera.id and camera.camera_type != body.camera_type:
        raise HTTPException(422, "Enter the source for the new camera type")
    if body.source is not None or not camera.id:
        try:
            camera.source = encrypt_text(validate_source(body.camera_type, body.source or ""))
        except ValueError as exc:
            raise HTTPException(422, str(exc))
    for key, value in body.model_dump(exclude={"source"}).items():
        setattr(camera, key, value)


@router.post("", status_code=201)
def add_camera(body: s.CameraIn, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    camera = Camera()
    _apply(camera, body, db)
    db.add(camera)
    db.flush()
    audit.record(db, user, "camera_created", "camera", camera.id, camera.name, client_ip(request))
    db.commit()
    return view(camera, user)


@router.put("/{camera_id}")
def edit_camera(camera_id: int, body: s.CameraIn, request: Request, user: User = Depends(admin_only),
                db: Session = Depends(get_db)):
    camera = get_camera(db, camera_id, user)
    restart = camera_id in cameras.workers
    if restart:
        cameras.stop(camera_id)
        db.refresh(camera)
    _apply(camera, body, db)
    audit.record(db, user, "camera_updated", "camera", camera.id, camera.name, client_ip(request))
    db.commit()
    if restart and camera.camera_type != "webrtc":
        cameras.start(camera_id)
    return view(camera, user)


@router.delete("/{camera_id}")
def delete_camera(camera_id: int, request: Request, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    camera = get_camera(db, camera_id, user)
    cameras.stop(camera_id)
    db.refresh(camera)
    audit.record(db, user, "camera_deleted", "camera", camera_id, camera.name, client_ip(request))
    db.delete(camera)
    db.commit()
    return {"message": "Deleted"}


@router.post("/{camera_id}/start")
def start_camera(camera_id: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    camera = get_camera(db, camera_id, user)
    if camera.camera_type == "webrtc":
        raise HTTPException(422, "WebRTC cameras play directly in the browser; there is nothing to start")
    if camera.camera_type == "drone" and not decrypt_text(camera.source):
        raise HTTPException(422, "No video source configured for this drone camera")
    cameras.start(camera_id)
    audit.record(db, user, "camera_started", "camera", camera_id)
    db.commit()
    return {"message": "Connecting"}


@router.post("/{camera_id}/stop")
def stop_camera(camera_id: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    get_camera(db, camera_id, user)
    cameras.stop(camera_id)
    audit.record(db, user, "camera_stopped", "camera", camera_id)
    db.commit()
    return {"message": "Stopped"}


@router.post("/{camera_id}/stream-ticket")
def stream_ticket(camera_id: int, request: Request, user: User = Depends(any_user), db: Session = Depends(get_db)):
    """<img> tags cannot send headers, so issue a 60-second ticket for this camera only."""
    get_camera(db, camera_id, user)
    return {"ticket": create_token(user.id, "stream", timedelta(seconds=60), cam=camera_id,
                                   sid=request.state.session_id)}


def _check_ticket(camera_id: int, ticket: str) -> int:
    try:
        payload = decode_token(ticket, "stream")
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired stream ticket")
    if payload.get("cam") != camera_id:
        raise HTTPException(403, "Ticket is for another camera")
    return payload["sid"]


@router.get("/{camera_id}/stream")
async def stream(camera_id: int, ticket: str = Query(...)):
    sid = _check_ticket(camera_id, ticket)
    worker = cameras.workers.get(camera_id)
    if not worker or worker.jpeg is None:
        raise HTTPException(503, "Camera is not delivering video")

    def revoked() -> bool:
        with SessionLocal() as db:
            session = db.get(UserSession, sid)
            return not session or session.revoked

    async def frames():
        last, checked = -1, 0
        while cameras.workers.get(camera_id) is worker and worker.jpeg is not None:
            checked += 1
            if checked % 150 == 0 and await asyncio.to_thread(revoked):
                return
            if worker.frame_no != last and worker.jpeg:
                last = worker.frame_no
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + worker.jpeg + b"\r\n"
            await asyncio.sleep(0.04)

    return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")


@router.get("/{camera_id}/snapshot")
def snapshot(camera_id: int, user: User = Depends(any_user), db: Session = Depends(get_db)):
    get_camera(db, camera_id, user)
    worker = cameras.workers.get(camera_id)
    if not worker or worker.jpeg is None:
        raise HTTPException(503, "Camera is not delivering video")
    return Response(worker.jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
