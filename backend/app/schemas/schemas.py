"""Request bodies with validation."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import IncidentStatus, Role, Severity

Username = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$")


class LoginIn(BaseModel):
    username: str = Field(max_length=50)
    password: str = Field(max_length=200)


class TwoFactorIn(BaseModel):
    challenge_token: str
    code: str = Field(min_length=6, max_length=20)


class RefreshIn(BaseModel):
    refresh_token: str


class RegisterIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str = Username
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(max_length=200)
    confirm_password: str = Field(max_length=200)


class PasswordChangeIn(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(max_length=200)


class CodeIn(BaseModel):
    code: str = Field(min_length=6, max_length=20)


class PasswordIn(BaseModel):
    password: str = Field(max_length=200)


class BiometricRegisterIn(BaseModel):
    device_key: str = Field(min_length=32, max_length=128)


class BiometricLoginIn(BaseModel):
    username: str = Field(max_length=50)
    device_key: str = Field(min_length=32, max_length=128)


class UserCreate(BaseModel):
    username: str = Username
    email: EmailStr
    full_name: str = Field("", max_length=120)
    password: str = Field(max_length=200)
    role: Role = Role.VIEWER
    access_expires_at: datetime | None = None


class UserUpdate(BaseModel):
    email: EmailStr | None = None
    full_name: str | None = Field(None, max_length=120)
    role: Role | None = None
    is_active: bool | None = None
    access_expires_at: datetime | None = None
    new_password: str | None = Field(None, max_length=200)
    reset_two_factor: bool = False


class CameraIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    camera_type: Literal["webcam", "rtsp", "http", "file", "webrtc", "drone"]
    source: str | None = Field(None, max_length=500)  # None on update keeps the stored value
    location: str = Field("", max_length=200)
    location_lat: float | None = Field(None, ge=-90, le=90)
    location_lng: float | None = Field(None, ge=-180, le=180)
    ai_enabled: bool = False
    restricted_zone: bool = False
    viewer_allowed: bool = True


class DroneIn(BaseModel):
    drone_code: str = Field(min_length=2, max_length=30, pattern=r"^[A-Za-z0-9_-]+$")
    name: str = Field(min_length=2, max_length=100)
    mode: Literal["simulated", "mavlink"] = "simulated"
    connection_string: str = Field("", max_length=255,
                                   pattern=r"^$|^(udp|udpin|udpout|tcp|tcpin):[\w.\-]+:\d{1,5}$|^(COM\d+|/dev/tty[\w]+)$")
    mavlink_id: int = Field(1, ge=1, le=254)
    latitude: float = Field(32.57, ge=-90, le=90)
    longitude: float = Field(75.12, ge=-180, le=180)


class CommandIn(BaseModel):
    command: Literal["takeoff", "land", "emergency_land", "move", "goto", "return_home", "track",
                     "stop", "gimbal", "spotlight", "siren"]
    params: dict[str, float | bool] = {}
    confirm: bool = False
    confirmation_text: str = Field("", max_length=100)


class AlertActionIn(BaseModel):
    note: str = Field("", max_length=2000)


class BulkAlertIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=200)
    action: Literal["acknowledge", "resolve", "false_positive"]


class ManualAlertIn(BaseModel):
    scenario: Literal["weapon", "face_match", "crowd", "intrusion"]
    camera_id: int | None = None
    confidence: float = Field(0.93, ge=0, le=1)


class IncidentIn(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str = Field("", max_length=5000)
    severity: Severity = Severity.MEDIUM
    assigned_to: int | None = None
    alert_ids: list[int] = Field([], max_length=100)


class IncidentUpdate(BaseModel):
    title: str | None = Field(None, min_length=3, max_length=200)
    description: str | None = Field(None, max_length=5000)
    severity: Severity | None = None
    assigned_to: int | None = None
    status: IncidentStatus | None = None


class BulkIncidentIn(BaseModel):
    ids: list[int] = Field(min_length=1, max_length=200)
    status: IncidentStatus


class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class LinkIn(BaseModel):
    alert_ids: list[int] = Field([], max_length=100)
    detection_ids: list[int] = Field([], max_length=100)


class DeviceTokenIn(BaseModel):
    token: str = Field(min_length=20, max_length=255)
