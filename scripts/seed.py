"""Create tables and load clearly labelled SAMPLE data. Safe to run repeatedly.

Usage (from the project folder):  python scripts/seed.py [--reset]"""
import argparse
import math
import random
import sys
from datetime import timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.core.config import settings  # noqa: E402
from app.core.crypto import encrypt_text  # noqa: E402
from app.core.database import Base, engine, session_scope, utcnow  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models import (Alert, AlertStatus, Camera, Detection, Drone, Incident, IncidentEvent,  # noqa: E402
                        IncidentStatus, Role, Severity, TelemetryRecord, User)

DEMO_USERS = [("admin", "DroneAdmin#2026", Role.ADMIN, "Sample Administrator"),
              ("operator", "DroneOperator#2026", Role.OPERATOR, "Sample Operator"),
              ("viewer", "DroneViewer#2026", Role.VIEWER, "Sample Viewer")]


def seed() -> str:
    if settings.is_production:
        raise SystemExit("Refusing to seed demo accounts in production. Use scripts/create_admin.py.")
    Base.metadata.create_all(engine)
    random.seed(14)
    with session_scope() as db:
        if db.query(User).count():
            return "Database already has users; nothing changed (use --reset to rebuild)."
        users = {}
        for username, password, role, name in DEMO_USERS:
            users[username] = User(username=username, email=f"{username}@example.com", full_name=name, role=role,
                                   password_hash=hash_password(password), must_change_password=True)
            db.add(users[username])
        cameras = [
            Camera(name="Sample Gate Webcam", camera_type="webcam", source=encrypt_text("0"),
                   location="Main gate", location_lat=32.5712, location_lng=75.1204, is_demo=True),
            Camera(name="Sample Perimeter Video", camera_type="file", source=encrypt_text("demo.mp4"),
                   location="North perimeter", location_lat=32.5725, location_lng=75.1221, ai_enabled=True,
                   is_demo=True),
            Camera(name="Sample RTSP Camera (not configured)", camera_type="rtsp",
                   source=encrypt_text("rtsp://192.0.2.10:554/stream"), location="Server room",
                   location_lat=32.5698, location_lng=75.1187, viewer_allowed=False, is_demo=True),
        ]
        drones = [Drone(drone_code="SIM-001", name="Simulated Falcon", latitude=32.5705, longitude=75.1196),
                  Drone(drone_code="SIM-002", name="Simulated Kite", latitude=32.5719, longitude=75.1215,
                        battery_level=78)]
        db.add_all(cameras + drones)
        db.flush()
        now = utcnow()
        for drone in drones:
            for i in range(30):
                db.add(TelemetryRecord(
                    drone_id=drone.id, latitude=drone.latitude + 0.0004 * math.sin(i / 5),
                    longitude=drone.longitude + 0.0004 * math.cos(i / 5), altitude=30.0,
                    battery_level=drone.battery_level - i * 0.1, heading=i * 12 % 360, speed=5.0,
                    flight_state="moving", is_simulated=True, timestamp=now - timedelta(minutes=60 - i)))
        alerts = []
        for i in range(24):
            kind = random.choice(["person", "person", "crowd", "weapon", "face_match"])
            conf = round(random.uniform(0.72, 0.97), 2)
            when = now - timedelta(days=random.randint(0, 13), hours=random.randint(0, 20))
            detection = Detection(camera_id=random.choice(cameras).id, detection_type=kind,
                                  label=f"sample {kind}", confidence=conf, created_at=when, updated_at=when,
                                  is_simulated=True, extra={"sample": True})
            db.add(detection)
            db.flush()
            if kind == "person":
                continue
            severity = {"crowd": Severity.MEDIUM, "weapon": Severity.HIGH, "face_match": Severity.HIGH}[kind]
            if conf >= 0.9:
                severity = Severity.CRITICAL if severity == Severity.HIGH else Severity.HIGH
            alert = Alert(detection_id=detection.id, camera_id=detection.camera_id, alert_type=kind,
                          source="Sample data", severity=severity, confidence=conf,
                          auto_escalated=conf >= 0.9, is_simulated=True, created_at=when, updated_at=when,
                          description=f"SAMPLE {kind.replace('_', ' ')} alert (not a real event).",
                          status=random.choice([AlertStatus.NEW, AlertStatus.ACKNOWLEDGED, AlertStatus.RESOLVED]))
            db.add(alert)
            alerts.append(alert)
        db.flush()
        for i, (title, status) in enumerate([("SAMPLE: Perimeter intrusion review", IncidentStatus.OPEN),
                                             ("SAMPLE: Crowd at main gate", IncidentStatus.INVESTIGATING),
                                             ("SAMPLE: Unattended object check", IncidentStatus.RESOLVED)]):
            created = now - timedelta(days=5 - i)
            incident = Incident(title=title, description="Sample record for demonstration.", status=status,
                                severity=[Severity.HIGH, Severity.MEDIUM, Severity.LOW][i], is_demo=True,
                                created_by=users["operator"].id, assigned_to=users["operator"].id,
                                created_at=created,
                                resolved_at=created + timedelta(hours=6) if status == IncidentStatus.RESOLVED else None)
            db.add(incident)
            db.flush()
            db.add(IncidentEvent(incident_id=incident.id, event_type="created",
                                 description="Sample incident created", user_id=users["operator"].id,
                                 created_at=created))
            if i < len(alerts):
                alerts[i].incident_id = incident.id
    return "Sample users, cameras, simulated drones, telemetry, detections, alerts and incidents created."


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reset", action="store_true", help="DELETE all data first")
    args = parser.parse_args()
    if args.reset:
        if settings.is_production:
            raise SystemExit("--reset is blocked in production")
        Base.metadata.drop_all(engine)
    print(seed())
