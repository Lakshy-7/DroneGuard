"""Owns simulator instances and MAVLink links; publishes and records telemetry."""
import threading

from loguru import logger

from app.alerts import engine as alert_engine
from app.core.config import settings
from app.core.database import session_scope, utcnow
from app.drone.mavlink_adapter import MavlinkLink
from app.drone.simulator import CommandError, SimulatedDrone
from app.models import Drone, TelemetryRecord
from app.services.serialize import row
from app.websocket.manager import hub

HISTORY_EVERY = 5  # ticks between stored telemetry rows


class DroneManager:
    def __init__(self) -> None:
        self.sims: dict[int, SimulatedDrone] = {}
        self.links: dict[int, MavlinkLink] = {}
        self._lock = threading.RLock()
        self._ticks = 0
        self._low_battery: set[int] = set()

    def _sim(self, drone: Drone) -> SimulatedDrone:
        sim = self.sims.get(drone.id)
        if sim is None:
            sim = self.sims[drone.id] = SimulatedDrone(drone.latitude, drone.longitude, drone.battery_level)
        return sim

    def connect(self, drone: Drone) -> None:
        with self._lock:
            if drone.mode == "simulated":
                self._sim(drone)
                drone.status = "online"
            else:
                if drone.id in self.links:
                    self.links.pop(drone.id).close()
                self.links[drone.id] = MavlinkLink(drone.connection_string, drone.mavlink_id)
                drone.status = "connecting"

    def disconnect(self, drone: Drone) -> None:
        with self._lock:
            link = self.links.pop(drone.id, None)
            if link:
                link.close()
            sim = self.sims.get(drone.id)
            if sim and sim.airborne:
                raise CommandError("Land the drone before disconnecting it")
            self.sims.pop(drone.id, None)
            drone.status = "offline"

    def remove(self, drone_id: int) -> None:
        with self._lock:
            link = self.links.pop(drone_id, None)
            if link:
                link.close()
            self.sims.pop(drone_id, None)

    def command(self, drone: Drone, name: str, params: dict) -> str:
        with self._lock:
            if drone.status == "offline":
                raise CommandError("Connect the drone first")
            if drone.mode == "simulated":
                return self._sim(drone).command(name, params)
            link = self.links.get(drone.id)
        if not link:
            raise CommandError("No MAVLink connection; press Connect")
        return link.command(name, params)

    def payload_state(self, drone_id: int) -> dict:
        sim = self.sims.get(drone_id)
        return {"gimbal": sim.gimbal, "spotlight": sim.spotlight, "siren": sim.siren} if sim else {}

    def tick(self, dt: float = 1.0) -> None:
        """Advance simulators / read links once. Called every second by the app."""
        self._ticks += 1
        updates, low = [], []
        with self._lock, session_scope() as db:
            for drone in db.query(Drone).filter(Drone.status != "offline"):
                if drone.mode == "simulated":
                    if not settings.SIMULATOR_ENABLED:
                        drone.status = "offline"
                        continue
                    sim = self._sim(drone)
                    sim.step(dt)
                    drone.status, drone.flight_state = "online", sim.state
                    drone.latitude, drone.longitude = sim.lat, sim.lng
                    drone.altitude, drone.heading = round(sim.altitude, 2), round(sim.heading, 1)
                    drone.battery_level, drone.speed = round(sim.battery, 2), round(sim.speed, 2)
                    drone.last_seen = utcnow()
                else:
                    link = self.links.get(drone.id)
                    if not link:  # server restarted: require an explicit reconnect
                        drone.status = "offline"
                        continue
                    drone.status = "online" if link.connected else "connecting"
                    if not link.connected:
                        continue  # never show stale values as live
                    for key, value in link.telemetry.items():
                        setattr(drone, key, value)
                    drone.last_seen = utcnow()
                if self._ticks % HISTORY_EVERY == 0:
                    db.add(TelemetryRecord(
                        drone_id=drone.id, latitude=drone.latitude, longitude=drone.longitude,
                        altitude=drone.altitude, battery_level=drone.battery_level, heading=drone.heading,
                        speed=drone.speed, flight_state=drone.flight_state,
                        is_simulated=drone.mode == "simulated"))
                if drone.battery_level < 20 and drone.flight_state != "landed":
                    if drone.id not in self._low_battery:
                        self._low_battery.add(drone.id)
                        low.append((drone.id, drone.name, drone.battery_level, drone.mode == "simulated"))
                elif drone.battery_level > 30:
                    self._low_battery.discard(drone.id)
                updates.append(row(drone, simulated=drone.mode == "simulated", **self.payload_state(drone.id)))
        for data in updates:
            hub.publish("telemetry", "update", data)
        for drone_id, name, battery, simulated in low:
            try:
                with session_scope() as db:
                    alert_engine.raise_alert(db, alert_type="drone_battery", source=name, drone_id=drone_id,
                                             description=f"Battery low ({battery:.0f}%)", simulated=simulated)
            except Exception:
                logger.exception("Could not raise battery alert")

    def close(self) -> None:
        with self._lock:
            for link in self.links.values():
                link.close()
            self.links.clear()


drones = DroneManager()
