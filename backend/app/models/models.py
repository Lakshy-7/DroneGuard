"""Database entities (see docs/DATABASE.md)."""
import enum
from datetime import datetime

from sqlalchemy import Boolean, JSON, ForeignKey, Index, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base, utcnow


class Role(str, enum.Enum):
    ADMIN = "ADMIN"
    OPERATOR = "OPERATOR"
    VIEWER = "VIEWER"


class Severity(str, enum.Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class AlertStatus(str, enum.Enum):
    NEW = "NEW"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"
    FALSE_POSITIVE = "FALSE_POSITIVE"


class IncidentStatus(str, enum.Enum):
    OPEN = "OPEN"
    INVESTIGATING = "INVESTIGATING"
    RESOLVED = "RESOLVED"
    CLOSED = "CLOSED"


class Stamped:
    id: Mapped[int] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow, index=True)
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)


class User(Stamped, Base):
    __tablename__ = "users"
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(120), unique=True)
    full_name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(128))
    role: Mapped[Role] = mapped_column(default=Role.VIEWER)
    is_active: Mapped[bool] = mapped_column(default=True)
    must_change_password: Mapped[bool] = mapped_column(default=False)
    access_expires_at: Mapped[datetime | None] = mapped_column(default=None)
    totp_secret: Mapped[str | None] = mapped_column(String(255), default=None)  # AES encrypted
    totp_enabled: Mapped[bool] = mapped_column(default=False)
    totp_last_step: Mapped[int] = mapped_column(default=0)
    recovery_codes: Mapped[list] = mapped_column(JSON, default=list)  # SHA-256 hashes
    biometric_hash: Mapped[str | None] = mapped_column(String(64), default=None)  # device key hash


class RegistrationLock(Base):
    __tablename__ = "registration_locks"
    id: Mapped[int] = mapped_column(primary_key=True)
    registration_closed: Mapped[bool] = mapped_column(Boolean, default=False)


class UserSession(Stamped, Base):
    __tablename__ = "user_sessions"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    refresh_jti: Mapped[str] = mapped_column(String(32))
    revoked: Mapped[bool] = mapped_column(default=False)
    ip_address: Mapped[str] = mapped_column(String(45), default="")


class Camera(Stamped, Base):
    __tablename__ = "cameras"
    name: Mapped[str] = mapped_column(String(100), unique=True)
    camera_type: Mapped[str] = mapped_column(String(20))  # webcam|rtsp|http|file|webrtc|drone
    source: Mapped[str] = mapped_column(Text, default="")  # AES encrypted
    location: Mapped[str] = mapped_column(String(200), default="")
    location_lat: Mapped[float | None]
    location_lng: Mapped[float | None]
    status: Mapped[str] = mapped_column(String(20), default="stopped")
    status_message: Mapped[str] = mapped_column(String(255), default="")
    last_seen: Mapped[datetime | None] = mapped_column(default=None)
    frame_rate: Mapped[float | None]
    resolution: Mapped[str] = mapped_column(String(20), default="")
    ai_enabled: Mapped[bool] = mapped_column(default=False)
    restricted_zone: Mapped[bool] = mapped_column(default=False)
    viewer_allowed: Mapped[bool] = mapped_column(default=True)
    is_demo: Mapped[bool] = mapped_column(default=False)


class Drone(Stamped, Base):
    __tablename__ = "drones"
    drone_code: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(100))
    mode: Mapped[str] = mapped_column(String(10), default="simulated")  # simulated|mavlink
    connection_string: Mapped[str] = mapped_column(String(255), default="")
    mavlink_id: Mapped[int] = mapped_column(default=1)
    status: Mapped[str] = mapped_column(String(20), default="offline")
    flight_state: Mapped[str] = mapped_column(String(20), default="landed")
    latitude: Mapped[float] = mapped_column(default=32.5700)
    longitude: Mapped[float] = mapped_column(default=75.1200)
    altitude: Mapped[float] = mapped_column(default=0.0)
    battery_level: Mapped[float] = mapped_column(default=100.0)
    heading: Mapped[float] = mapped_column(default=0.0)
    speed: Mapped[float] = mapped_column(default=0.0)
    last_seen: Mapped[datetime | None] = mapped_column(default=None)


class TelemetryRecord(Base):
    __tablename__ = "telemetry"
    id: Mapped[int] = mapped_column(primary_key=True)
    drone_id: Mapped[int] = mapped_column(ForeignKey("drones.id", ondelete="CASCADE"))
    latitude: Mapped[float]
    longitude: Mapped[float]
    altitude: Mapped[float]
    battery_level: Mapped[float]
    heading: Mapped[float]
    speed: Mapped[float] = mapped_column(default=0.0)
    flight_state: Mapped[str] = mapped_column(String(20))
    is_simulated: Mapped[bool] = mapped_column(default=True)
    timestamp: Mapped[datetime] = mapped_column(default=utcnow)
    __table_args__ = (Index("ix_telemetry_drone_time", "drone_id", "timestamp"),)


class Detection(Stamped, Base):
    __tablename__ = "detections"
    camera_id: Mapped[int | None] = mapped_column(ForeignKey("cameras.id", ondelete="SET NULL"), index=True)
    drone_id: Mapped[int | None] = mapped_column(ForeignKey("drones.id", ondelete="SET NULL"), index=True)
    incident_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id", ondelete="SET NULL"), index=True)
    detection_type: Mapped[str] = mapped_column(String(30), index=True)
    label: Mapped[str] = mapped_column(String(100), default="")
    confidence: Mapped[float]
    bounding_box: Mapped[list | None] = mapped_column(JSON)  # [x1, y1, x2, y2] pixels
    track_id: Mapped[int | None]
    extra: Mapped[dict] = mapped_column(JSON, default=dict)
    frame_evidence_id: Mapped[int | None] = mapped_column(ForeignKey("evidence_files.id", ondelete="SET NULL"))
    is_simulated: Mapped[bool] = mapped_column(default=False)


class Alert(Stamped, Base):
    __tablename__ = "alerts"
    detection_id: Mapped[int | None] = mapped_column(ForeignKey("detections.id", ondelete="SET NULL"))
    camera_id: Mapped[int | None] = mapped_column(ForeignKey("cameras.id", ondelete="SET NULL"), index=True)
    drone_id: Mapped[int | None] = mapped_column(ForeignKey("drones.id", ondelete="SET NULL"), index=True)
    incident_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id", ondelete="SET NULL"), index=True)
    evidence_id: Mapped[int | None] = mapped_column(ForeignKey("evidence_files.id", ondelete="SET NULL"))
    alert_type: Mapped[str] = mapped_column(String(30), index=True)
    source: Mapped[str] = mapped_column(String(100))
    severity: Mapped[Severity] = mapped_column(index=True)
    status: Mapped[AlertStatus] = mapped_column(default=AlertStatus.NEW, index=True)
    confidence: Mapped[float | None]
    description: Mapped[str] = mapped_column(Text, default="")
    auto_escalated: Mapped[bool] = mapped_column(default=False)
    occurrence_count: Mapped[int] = mapped_column(default=1)
    is_simulated: Mapped[bool] = mapped_column(default=False)
    acknowledged_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    acknowledged_at: Mapped[datetime | None] = mapped_column(default=None)
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    resolved_at: Mapped[datetime | None] = mapped_column(default=None)
    resolution_note: Mapped[str] = mapped_column(Text, default="")


class Incident(Stamped, Base):
    __tablename__ = "incidents"
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[IncidentStatus] = mapped_column(default=IncidentStatus.OPEN, index=True)
    severity: Mapped[Severity] = mapped_column(default=Severity.MEDIUM, index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    assigned_to: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    resolved_at: Mapped[datetime | None] = mapped_column(default=None)
    closed_at: Mapped[datetime | None] = mapped_column(default=None)
    is_demo: Mapped[bool] = mapped_column(default=False)
    events: Mapped[list["IncidentEvent"]] = relationship(
        cascade="all, delete-orphan", order_by="IncidentEvent.id")


class IncidentEvent(Stamped, Base):
    __tablename__ = "incident_events"
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id", ondelete="CASCADE"), index=True)
    event_type: Mapped[str] = mapped_column(String(30))
    description: Mapped[str] = mapped_column(Text)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    linked_alert_id: Mapped[int | None] = mapped_column(ForeignKey("alerts.id", ondelete="SET NULL"))


class EvidenceFile(Stamped, Base):
    __tablename__ = "evidence_files"
    incident_id: Mapped[int | None] = mapped_column(
        ForeignKey("incidents.id", ondelete="SET NULL"), index=True)
    original_name: Mapped[str] = mapped_column(String(255))
    stored_name: Mapped[str] = mapped_column(String(80), unique=True)  # encrypted on disk
    content_type: Mapped[str] = mapped_column(String(50))
    size_bytes: Mapped[int]
    sha256: Mapped[str] = mapped_column(String(64))
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    username: Mapped[str] = mapped_column(String(50), default="")
    action: Mapped[str] = mapped_column(String(60), index=True)
    resource_type: Mapped[str] = mapped_column(String(40), default="")
    resource_id: Mapped[str] = mapped_column(String(40), default="")
    detail: Mapped[str] = mapped_column(String(500), default="")
    ip_address: Mapped[str] = mapped_column(String(45), default="")
    timestamp: Mapped[datetime] = mapped_column(default=utcnow, index=True)


class Notification(Stamped, Base):
    __tablename__ = "notifications"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    alert_id: Mapped[int | None] = mapped_column(ForeignKey("alerts.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text, default="")
    channel: Mapped[str] = mapped_column(String(10), default="in_app")  # in_app|fcm
    delivery_status: Mapped[str] = mapped_column(String(20), default="stored")
    read: Mapped[bool] = mapped_column(default=False)


class DeviceToken(Stamped, Base):
    __tablename__ = "device_tokens"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token: Mapped[str] = mapped_column(String(255), unique=True)


class FaceEnrollment(Stamped, Base):
    __tablename__ = "face_enrollments"
    person_name: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(20), default="watchlist")  # watchlist|authorized
    consent_reference: Mapped[str] = mapped_column(String(200))
    embedding: Mapped[bytes] = mapped_column(LargeBinary)  # AES encrypted float32 vector
    enrolled_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    is_active: Mapped[bool] = mapped_column(default=True)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[str] = mapped_column(String(255))
    updated_at: Mapped[datetime] = mapped_column(default=utcnow, onupdate=utcnow)
