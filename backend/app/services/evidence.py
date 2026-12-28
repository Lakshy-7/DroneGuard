"""Encrypted evidence storage. File type is decided from the content, never the file name."""
import hashlib
import uuid

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.crypto import decrypt_bytes, encrypt_bytes
from app.models import EvidenceFile


def sniff(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[4:8] == b"ftyp":
        return "video/mp4"
    if data.startswith(b"RIFF") and data[8:12] == b"AVI ":
        return "video/x-msvideo"
    if data.startswith(b"\x1a\x45\xdf\xa3"):
        return "video/webm"
    return None


def save(db: Session, data: bytes, original_name: str, user_id: int | None = None,
         incident_id: int | None = None) -> EvidenceFile:
    content_type = sniff(data)
    if content_type is None:
        raise ValueError("Only JPEG, PNG, MP4, AVI and WebM evidence is accepted")
    if len(data) > settings.MAX_UPLOAD_MB * 1024 * 1024:
        raise ValueError(f"File exceeds {settings.MAX_UPLOAD_MB} MB")
    settings.evidence_dir.mkdir(parents=True, exist_ok=True)
    stored = uuid.uuid4().hex + ".enc"
    (settings.evidence_dir / stored).write_bytes(encrypt_bytes(data))
    record = EvidenceFile(incident_id=incident_id, original_name=original_name[-255:], stored_name=stored,
                          content_type=content_type, size_bytes=len(data),
                          sha256=hashlib.sha256(data).hexdigest(), uploaded_by=user_id)
    db.add(record)
    db.flush()
    return record


def load(record: EvidenceFile) -> bytes:
    data = decrypt_bytes((settings.evidence_dir / record.stored_name).read_bytes())
    if hashlib.sha256(data).hexdigest() != record.sha256:
        raise ValueError("Evidence integrity check failed")
    return data
