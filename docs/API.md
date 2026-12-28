# API
Interactive reference: `/docs` on the backend. All routes need `Authorization: Bearer <token>` except
health, login, 2FA, refresh, biometric login, registration and `/api/auth/config`.

| Area | Routes | Roles |
|---|---|---|
| Auth | `/api/auth/*` | all |
| Users, audit | `/api/users`, `/api/audit-logs` | admin |
| Cameras | `/api/cameras` (CRUD admin; start/stop operator; view all permitted) | |
| AI | `/api/ai/status`, `/api/ai/analyze`, `/api/detections`, `/api/demo/scenario` | staff |
| Faces | `/api/faces` | admin |
| Drones | `/api/drones`, `/{id}/connect`, `/{id}/commands`, `/{id}/telemetry` | view all; command staff |
| Alerts | `/api/alerts`, `/{id}/acknowledge|resolve|false_positive`, `/bulk` | view all; act staff |
| Incidents | `/api/incidents`, notes, links, evidence, `report.pdf`, `export.csv` | view all; edit staff; delete admin |
| Analytics | `/api/dashboard`, `/api/analytics`, `/report.pdf|csv` | all |
| Settings | `/api/settings` | read all; write admin |

## WebSocket `/ws`
Send `{"type":"auth","token":"..."}` first. Optional `{"type":"subscribe","topics":["alerts"]}`.
Topics: `alerts`, `telemetry`, `detections`, `incidents`, `cameras`. Viewers receive no detection or
incident events and no alerts from hidden cameras.
