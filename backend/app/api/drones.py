from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import admin_only, any_user, client_ip, staff
from app.drone.manager import drones
from app.drone.simulator import CommandError
from app.models import Drone, Role, TelemetryRecord, User
from app.schemas import schemas as s
from app.services import audit
from app.services.serialize import row

router = APIRouter(prefix="/api/drones", tags=["Drones"])


def view(drone: Drone) -> dict:
    return row(drone, simulated=drone.mode == "simulated", **drones.payload_state(drone.id))


def get_drone(db: Session, drone_id: int) -> Drone:
    drone = db.get(Drone, drone_id)
    if not drone:
        raise HTTPException(404, "Drone not found")
    return drone


@router.get("")
def list_drones(_: User = Depends(any_user), db: Session = Depends(get_db)):
    return [view(d) for d in db.query(Drone).order_by(Drone.id)]


@router.get("/config")
def drone_config(_: User = Depends(any_user)):
    return {"real_commands_enabled": settings.ENABLE_REAL_DRONE_COMMANDS,
            "simulator_enabled": settings.SIMULATOR_ENABLED}


def _check(body: s.DroneIn, db: Session, drone_id: int | None) -> None:
    if body.mode == "mavlink" and not body.connection_string:
        raise HTTPException(422, "A MAVLink drone needs a connection string, e.g. udp:127.0.0.1:14550")
    if db.query(Drone).filter(Drone.drone_code == body.drone_code, Drone.id != drone_id).first():
        raise HTTPException(409, "Drone ID already registered")


@router.post("", status_code=201)
def register_drone(body: s.DroneIn, request: Request, user: User = Depends(admin_only),
                   db: Session = Depends(get_db)):
    _check(body, db, None)
    drone = Drone(**body.model_dump())
    db.add(drone)
    db.flush()
    audit.record(db, user, "drone_registered", "drone", drone.id, drone.drone_code, client_ip(request))
    db.commit()
    return view(drone)


@router.put("/{drone_id}")
def edit_drone(drone_id: int, body: s.DroneIn, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    drone = get_drone(db, drone_id)
    if drone.status != "offline":
        raise HTTPException(409, "Disconnect the drone before editing it")
    _check(body, db, drone_id)
    for key, value in body.model_dump().items():
        setattr(drone, key, value)
    drones.remove(drone_id)
    audit.record(db, user, "drone_updated", "drone", drone_id)
    db.commit()
    return view(drone)


@router.delete("/{drone_id}")
def delete_drone(drone_id: int, user: User = Depends(admin_only), db: Session = Depends(get_db)):
    drone = get_drone(db, drone_id)
    if drone.flight_state not in ("landed", "disarmed"):
        raise HTTPException(409, "Land the drone before deleting it")
    drones.remove(drone_id)
    audit.record(db, user, "drone_deleted", "drone", drone_id, drone.drone_code)
    db.delete(drone)
    db.commit()
    return {"message": "Deleted"}


def _connection(db: Session, drone_id: int, action: str, user: User) -> dict:
    drone = get_drone(db, drone_id)
    if drone.mode == "mavlink" and user.role != Role.ADMIN:
        raise HTTPException(403, "Only administrators may connect real hardware")
    try:
        drones.connect(drone) if action == "connect" else drones.disconnect(drone)
    except CommandError as exc:
        raise HTTPException(409, str(exc))
    audit.record(db, user, f"drone_{action}", "drone", drone_id)
    db.commit()
    return view(drone)


@router.post("/{drone_id}/connect")
def connect(drone_id: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    return _connection(db, drone_id, "connect", user)


@router.post("/{drone_id}/disconnect")
def disconnect(drone_id: int, user: User = Depends(staff), db: Session = Depends(get_db)):
    return _connection(db, drone_id, "disconnect", user)


@router.post("/{drone_id}/commands")
def command(drone_id: int, body: s.CommandIn, request: Request, user: User = Depends(staff),
            db: Session = Depends(get_db)):
    drone = get_drone(db, drone_id)
    if drone.mode == "mavlink":
        # Real aircraft: server switch + administrator + explicit typed confirmation.
        if not settings.ENABLE_REAL_DRONE_COMMANDS:
            raise HTTPException(403, "Real drone commands are disabled (ENABLE_REAL_DRONE_COMMANDS=false)")
        if user.role != Role.ADMIN:
            raise HTTPException(403, "Only administrators may command real drones")
        if not body.confirm or body.confirmation_text != drone.drone_code:
            raise HTTPException(428, f"Type the drone ID '{drone.drone_code}' to confirm this real command")
    try:
        message = drones.command(drone, body.command, body.params)
    except CommandError as exc:
        audit.record(db, user, "drone_command_rejected", "drone", drone_id, f"{body.command}: {exc}")
        db.commit()
        raise HTTPException(409, str(exc))
    except (KeyError, ValueError, TypeError):
        raise HTTPException(422, "Missing or invalid command parameters")
    audit.record(db, user, "drone_command", "drone", drone_id,
                 f"{'SIMULATED' if drone.mode == 'simulated' else 'REAL'} {body.command} {body.params}",
                 client_ip(request))
    db.commit()
    return {"message": message, "simulated": drone.mode == "simulated"}


@router.get("/{drone_id}/telemetry")
def telemetry(drone_id: int, limit: int = Query(100, le=1000), _: User = Depends(any_user),
              db: Session = Depends(get_db)):
    get_drone(db, drone_id)
    records = (db.query(TelemetryRecord).filter(TelemetryRecord.drone_id == drone_id)
               .order_by(TelemetryRecord.id.desc()).limit(limit).all())
    return [row(r) for r in reversed(records)]
