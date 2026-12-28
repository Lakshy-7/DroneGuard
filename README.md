# DroneGuard: Drone Surveillance and Alert Management System

Version 1.0.0. Built from the project synopsis and Project Presentation I (Department of CSE, Central
University of Jammu; Group 14: Aaryan Kumar, Akarsh, Lakshy Choudhary, Ayush Katiyar; guide:
Prof. Palvinder Singh Mann).

## Live Deployment

- **Frontend:** https://drone-guard-chi.vercel.app/
- **Backend API:** https://droneguard-backend.onrender.com
- **Backend health check:** https://droneguard-backend.onrender.com/api/health

The frontend is hosted on Vercel and the backend API is hosted on Render. The backend health
endpoint can be opened to check whether the API is responding. Hosted availability and
hardware-dependent AI features may vary with the deployment environment.

**Read [docs/STATUS.md](docs/STATUS.md) first.** It lists what was tested, what was not, and what is pending.

## Objectives
Unified drone and camera surveillance, AI-assisted threat detection, rule-based alerts with escalation,
an incident lifecycle with evidence, role-based secure access, and web plus mobile clients.

## Features and how to use them

| Feature | Demo mode (no hardware) | Needs hardware, weights or credentials |
|---|---|---|
| Login, roles, TOTP 2FA, recovery codes, audit log | Works | |
| Person detection, tracking, crowd density | Works (YOLOv8n, after AI install) | |
| Loitering / rapid movement | Works (rule-based heuristic, not a trained model) | |
| Weapon detection | SIMULATED scenario button only | Custom weapon weights |
| Face recognition | Initial YuNet + SFace self-photo test successful | OpenCV Zoo models; consented reference photos. Broader validation pending |
| Cameras: video file, browser webcam | Works | |
| Cameras: server webcam, RTSP, HTTP, WebRTC (WHEP) | Status shows offline without a device | A camera or stream server |
| Drones | Simulator (labelled SIMULATED) | Vehicle or ArduPilot SITL for MAVLink |
| Alerts, incidents, evidence, PDF/CSV, analytics | Works | |
| Map | Works with internet (OpenStreetMap tiles) | |
| Mobile app | In-app notifications | Flutter SDK; Maps key; Firebase project for push |

## Technology stack
Python 3.11, FastAPI, SQLAlchemy, Pydantic, Alembic, SQLite / MySQL / PostgreSQL, Redis (optional), PyTorch,
Ultralytics YOLOv8, OpenCV, scikit-learn, pymavlink, React 19, Vite, Material UI, Zustand, Recharts,
Leaflet, Flutter, Docker Compose, Nginx.

## Architecture
```
React dashboard   Flutter app
        \\            /   REST + WebSocket
          FastAPI  ---- AI engine (person, weapon, face, crowd, tracker)
          |  |  \\------ camera workers (OpenCV)
          |  |  \\------ drone manager (simulator | MAVLink)
          |  \\--------- alert engine -> incidents -> reports
      SQLite/MySQL, Redis (rate limiting), encrypted evidence files
```
Folders: `backend/` (API in `app/api`, AI in `app/ai`, drones in `app/drone`, cameras in `app/camera`),
`frontend/`, `mobile/`, `scripts/`, `docker/`, `nginx/`, `data/`, `docs/`, `tests/e2e/`.

## Install and run on Windows (PowerShell)
Install first: **Python 3.11** (with the `py` launcher) and **Node.js 20+**.

```powershell
Expand-Archive .\\DroneGuard_Complete_Project.zip -DestinationPath .
cd .\\DroneGuard
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\\scripts\\setup.ps1            # add -SkipAI to skip the large PyTorch download
.\\scripts\\start-backend.ps1    # window 1: http://127.0.0.1:8000
.\\scripts\\start-frontend.ps1   # window 2: http://localhost:5173
```

### Manual equivalent
```powershell
py -3.11 -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r backend\\requirements.txt
.\\.venv\\Scripts\\python.exe -m pip install -r backend\\requirements-ai.txt
.\\.venv\\Scripts\\python.exe scripts\\download_models.py
.\\.venv\\Scripts\\python.exe scripts\\generate_env.py
.\\.venv\\Scripts\\python.exe scripts\\make_sample_video.py
.\\.venv\\Scripts\\python.exe scripts\\seed.py
.\\.venv\\Scripts\\python.exe scripts\\init_db.py
cd backend; ..\\.venv\\Scripts\\python.exe main.py
# second window
cd frontend; npm ci; npm run dev
```

## Demo credentials (sample data only)
| Role | Username | Password |
|---|---|---|
| Admin | `admin` | `DroneAdmin#2026` |
| Operator | `operator` | `DroneOperator#2026` |
| Viewer | `viewer` | `DroneViewer#2026` |

These are public. Change them before any real use. With `APP_ENV=production` the server refuses to
seed them, blocks users flagged for a password change until they change it, and disables demo scenarios.
Create a production administrator with `.\.venv\Scripts\python.exe scripts\create_admin.py`.

## Five-minute demonstration
1. Sign in as `admin`. 2. **Live Cameras**: start *Sample Perimeter Video* (person boxes appear with AI installed).
3. **Drones**: Connect, Take off, move; watch **Drone Map**. 4. **AI Detection**: create a SIMULATED weapon alert.
5. **Alerts**: acknowledge it and create an incident; add a note and evidence; download the PDF report.

## Database
SQLite by default (`data/droneguard.db`). For MySQL set
`DATABASE_URL=mysql+pymysql://user:password@host:3306/droneguard` in `.env`, then run
`scripts\init_db.py`. Schema changes: `cd backend; alembic revision --autogenerate -m "..."`.
See [docs/DATABASE.md](docs/DATABASE.md). Redis is optional: set `REDIS_URL`.

## Environment variables
See [.env.example](.env.example); every entry is commented. `SECRET_KEY` signs tokens. `ENCRYPTION_KEY`
(AES-256-GCM) protects evidence, face embeddings, TOTP secrets and camera URLs: back it up. The
database file as a whole is not encrypted.

## AI models
[docs/AI_MODELS.md](docs/AI_MODELS.md): person model, weapon weights, face models and checksum verification.

## Cameras
Camera Management, **Add camera**. Webcam source is a device index (`0`); RTSP is
`rtsp://user:pass@host:554/path`; video files go in `data/sample_videos` (or use **Upload video**);
WebRTC needs a WHEP URL (for example from MediaMTX). The **AI Detection** page can use your browser webcam.
Only add cameras you are authorised to monitor.

## Drones
[docs/DRONES.md](docs/DRONES.md): simulator, MAVLink settings and the safety gates for real commands.

## Mobile app
[docs/MOBILE.md](docs/MOBILE.md). The app has not been compiled yet.

## API documentation
With the backend running open http://127.0.0.1:8000/docs. Overview: [docs/API.md](docs/API.md).

## Docker
```powershell
py -3.11 scripts\\generate_env.py       # set INSTALL_AI=true in .env for YOLO
docker compose up --build -d
docker compose exec backend python /srv/scripts/seed.py     # optional sample data
# http://localhost:8080
```
The web port is bound to localhost. For network access add TLS first (`nginx/tls.conf.example`).
A container cannot open a Windows webcam; use the browser webcam instead.

## Testing
```powershell
cd backend; ..\\.venv\\Scripts\\python.exe -m pytest -q
cd ..\\frontend; npm run build
# browser test: with backend and frontend running on a freshly seeded throw-away database
cd ..; npm i --no-save playwright; node tests\\e2e\\dashboard.e2e.mjs http://localhost:5173
# mobile
cd mobile; flutter analyze; flutter test
```

## Troubleshooting
| Problem | Fix |
|---|---|
| `running scripts is disabled` | Run the `Set-ExecutionPolicy` line above |
| `py -3.11` not found | Install Python 3.11 from python.org |
| Camera stays offline | Check the URL or device index; close other apps using the webcam |
| Person detection unavailable | Install `requirements-ai.txt`, run `download_models.py` |
| Browser webcam blocked | Use `localhost` or HTTPS and allow the permission |
| Map is grey | Tiles need internet access |
| Port in use | Set `PORT` in `.env` (and `VITE_BACKEND` for the frontend) |
| Cannot decrypt evidence | `ENCRYPTION_KEY` changed; restore the original |

## Responsible use
AI results are unverified predictions that a person must review. Face recognition is off by default,
needs recorded consent or legal authority, and never names a face that is not enrolled. Drone flight and
surveillance are regulated (in India by the DGCA Drone Rules and data protection law): obtain approval first.

## Licences
Ultralytics YOLOv8 is AGPL-3.0 (or commercial); review this before distributing or hosting the system.
No model weights or third-party footage are included in the ZIP.
