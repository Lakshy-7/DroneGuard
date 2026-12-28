"""FastAPI application: routers, middleware, error handling, WebSocket and background tasks."""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from loguru import logger

from app.alerts import engine as alert_engine
from app.api import alerts, auth, cameras, detections, drones, incidents, system, users
from app.camera.manager import cameras as camera_manager
from app.core.config import settings
from app.core.database import Base, SessionLocal, engine, session_scope
from app.core.deps import client_ip, user_from_access_token
from app.core.logging import setup_logging
from app.core.ratelimit import limiter
from app.drone.manager import drones as drone_manager
from app.models import Camera, RegistrationLock, User
from app.websocket.manager import TOPICS, Client, hub


async def _background() -> None:
    seconds = 0
    while True:
        try:
            await asyncio.to_thread(drone_manager.tick, 1.0)
            seconds += 1
            if seconds % 30 == 0:
                def escalate():
                    with session_scope() as db:
                        alert_engine.escalate_stale(db)
                await asyncio.to_thread(escalate)
        except Exception:
            logger.exception("Background task error")
        await asyncio.sleep(1)


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging()
    settings.validate_runtime()
    if not settings.is_production:
        Base.metadata.create_all(engine)
    with session_scope() as db:
        if db.get(RegistrationLock, 1) is None:
            db.add(RegistrationLock(id=1, registration_closed=db.query(User).count() > 0))
    with session_scope() as db:  # no stream survives a restart
        db.query(Camera).update({"status": "stopped", "status_message": ""})
    hub.loop = asyncio.get_running_loop()
    task = asyncio.create_task(_background())
    logger.info("DroneGuard API started ({})", settings.APP_ENV)
    yield
    task.cancel()
    await asyncio.to_thread(camera_manager.stop_all)
    drone_manager.close()


app = FastAPI(title="DroneGuard API", version="1.0.0", lifespan=lifespan,
              description="Drone surveillance and alert management")

if settings.TRUSTED_HOSTS != "*":
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.TRUSTED_HOSTS.split(","))


@app.middleware("http")
async def protect(request: Request, call_next):
    if request.url.path.startswith("/api") and not limiter.allow(
            f"api:{client_ip(request)}", settings.RATE_LIMIT_PER_MINUTE):
        return JSONResponse({"detail": "Rate limit exceeded"}, status_code=429)
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


# Added last so that CORS headers are also present on rate-limit responses.
# Bearer tokens (not cookies) are used, so browsers attach no ambient credentials (no CSRF surface).
app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS.split(","),
                   allow_methods=["*"], allow_headers=["*"], expose_headers=["Content-Disposition"])


@app.exception_handler(Exception)
async def unhandled(request: Request, exc: Exception):
    logger.opt(exception=exc).error("Unhandled error on {} {}", request.method, request.url.path)
    return JSONResponse({"detail": "Internal server error"}, status_code=500)


for module in (auth, users, cameras, detections, drones, alerts, incidents, system):
    app.include_router(module.router)


@app.get("/api/health", tags=["Health"])
def health():
    return {"status": "ok", "version": app.version}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    """First message must be {"type":"auth","token":...}; tokens are kept out of URLs."""
    await ws.accept()

    def authenticate(token: str):
        with SessionLocal() as db:
            user, _ = user_from_access_token(db, token)
            return user.role.value

    try:
        first = await asyncio.wait_for(ws.receive_json(), timeout=10)
        token = str(first.get("token", ""))
        role = await asyncio.to_thread(authenticate, token)
    except (HTTPException, asyncio.TimeoutError, ValueError, KeyError, AttributeError):
        await ws.close(code=4401)
        return
    except WebSocketDisconnect:
        return

    client = Client(ws, role)
    hub.clients.add(client)
    await ws.send_json({"topic": "system", "event": "ready", "data": {"topics": sorted(TOPICS)}})

    async def sender():
        while True:
            try:
                await ws.send_json(await asyncio.wait_for(client.queue.get(), timeout=20))
            except asyncio.TimeoutError:
                try:  # periodically drop connections whose session was revoked
                    await asyncio.to_thread(authenticate, token)
                except HTTPException:
                    await ws.close(code=4401)
                    return
                await ws.send_json({"topic": "system", "event": "ping", "data": {}})

    async def receiver():
        while True:
            message = await ws.receive_json()
            if isinstance(message, dict) and message.get("type") == "subscribe":
                client.topics = TOPICS & set(message.get("topics", []))
                await ws.send_json({"topic": "system", "event": "subscribed",
                                    "data": {"topics": sorted(client.topics)}})

    tasks = [asyncio.create_task(sender()), asyncio.create_task(receiver())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        hub.clients.discard(client)
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
