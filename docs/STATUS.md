# Status: completed, simulated, untested and pending

Build environment: Linux, Python 3.11, Node 22, CPU only. **Not tested on Windows.**

## Tested
| What | How |
|---|---|
| Backend: auth, 2FA, recovery codes, RBAC, sessions, biometric key, production lockdown | pytest (SQLite) |
| Alerts, thresholds, escalation, incidents, evidence encryption, PDF/CSV, analytics, WebSocket | pytest |
| Drone simulator, drone API, safety gates | pytest |
| MAVLink adapter: telemetry, take-off, limits | pytest against `scripts/fake_vehicle.py` (a stub, not a flight simulator) |
| Person detection (real YOLOv8n), video camera, unreachable RTSP, tracking, crowd logic | pytest and browser test |
| Dashboard: 16 browser scenarios incl. roles, phone-width layout | Playwright + Chrome, fake webcam device |
| MariaDB 10.x/11.x as a MySQL-compatible database, Redis rate limiting, Nginx proxy config | browser test ran on this stack |
| Alembic migration matches the models | `alembic check` |

## Simulated
Drone telemetry and commands in simulated mode; the *Create SIMULATED alert* scenarios; seed data
(marked SAMPLE / SIMULATED); the fake MAVLink vehicle.

## Not tested
| Item | Reason |
|---|---|
| Face detection, enrollment, recognition with real models | Model files could not be obtained; **pending** |
| Weapon detection with a weapon model | No suitable weights; only the rejection paths are tested |
| Flutter app (analyse, build, run) | No Flutter SDK available |
| Firebase push, Google Maps | No SDK or credentials |
| Real drone or ArduPilot SITL | No hardware or SITL |
| Physical webcam, working RTSP server, WebRTC/WHEP playback | No devices or media server |
| Docker image build and `docker compose up` | No Docker daemon (compose file syntax validated only) |
| MySQL server itself | MariaDB was used |
| PowerShell scripts | No Windows or PowerShell |
| GPU inference | No GPU |
| Map tile rendering | Tile server unreachable from the build environment |
| Load, latency and security audits | Not performed. The synopsis figures (<100 ms, 50-100 ms GPU) are unverified |

## Pending or different from the synopsis
- Face pipeline uses OpenCV YuNet + SFace, not FaceNet.
- Behaviour analysis is two heuristics, not a trained anomaly model.
- Auto-tracking is simulated only; camera detections do not steer a drone.
- Drone video is not ingested over MAVLink; add its stream URL as a camera.
- AES-256 covers sensitive files and fields, not the whole database. TLS needs your certificate.
- Role permissions are per route (plus camera visibility), not configurable per resource.
- Account expiry is supported; per-permission expiry is not.
- No mission planning, swarm control, ANPR, SIEM, audio analysis (listed as future work).
- No data-retention job; single backend process only (camera and drone state live in memory).
