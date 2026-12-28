# Database
SQLAlchemy models: `backend/app/models/models.py`. Migration: `backend/migrations/versions/0001_initial_schema.py`.

| Table | Purpose and relationships |
|---|---|
| users, user_sessions | Accounts; revocable login sessions (FK user) |
| cameras, drones | Devices |
| telemetry | Drone history (FK drone, indexed with time) |
| detections | FK camera, drone, incident, evidence file |
| alerts | FK detection, camera, drone, incident, evidence, acknowledging/resolving user |
| incidents, incident_events | Lifecycle and timeline (FK users, alert) |
| evidence_files | Encrypted file metadata and SHA-256 (FK incident) |
| notifications, device_tokens | Per-user notices and FCM tokens |
| face_enrollments | Encrypted embeddings and consent reference |
| audit_logs, settings | Audit trail; runtime settings |

All times are UTC. Telemetry, detections and audit logs grow without limit: there is no retention job yet.
