"""Convert ORM rows to JSON-safe dictionaries. Secrets are never included."""
import enum
from datetime import datetime

HIDDEN = {"password_hash", "totp_secret", "recovery_codes", "biometric_hash", "totp_last_step",
          "embedding", "stored_name", "refresh_jti"}


def row(obj, **extra) -> dict:
    out = {}
    for column in obj.__table__.columns:
        # A camera's "source" holds stream credentials; an alert's "source" is just a display name.
        if column.name in HIDDEN or (obj.__tablename__ == "cameras" and column.name == "source"):
            continue
        value = getattr(obj, column.name)
        if isinstance(value, datetime):
            value = value.isoformat() + "Z"
        elif isinstance(value, enum.Enum):
            value = value.value
        out[column.name] = value
    out.update(extra)
    return out


def page(query, limit: int, offset: int, fn=row) -> dict:
    return {"total": query.order_by(None).count(), "items": [fn(x) for x in query.offset(offset).limit(limit)]}
