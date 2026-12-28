"""MAVLink link to a real vehicle or SITL (ArduPilot command conventions).

Only tested against a software stub in this project: verify in SITL before any real flight."""
import math
import os
import threading
import time

os.environ.setdefault("MAVLINK20", "1")
from pymavlink import mavutil  # noqa: E402

from app.drone.simulator import MAX_ALTITUDE, CommandError  # noqa: E402

mav = mavutil.mavlink


class MavlinkLink:
    def __init__(self, connection_string: str, system_id: int) -> None:
        self.connection_string, self.system_id = connection_string, system_id
        self.telemetry: dict = {}
        self.last_heartbeat = 0.0
        self.error = ""
        self._stop = threading.Event()
        self._send_lock = threading.Lock()
        self._conn = None
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    @property
    def connected(self) -> bool:
        return time.monotonic() - self.last_heartbeat < 5

    def _run(self) -> None:
        try:
            self._conn = mavutil.mavlink_connection(self.connection_string, source_system=255)
        except Exception as exc:
            self.error = f"Connection failed: {type(exc).__name__}"
            return
        while not self._stop.is_set():
            try:
                msg = self._conn.recv_match(blocking=True, timeout=1)
            except Exception as exc:
                self.error = type(exc).__name__
                time.sleep(1)
                continue
            if msg is None or msg.get_srcSystem() != self.system_id:
                continue
            kind = msg.get_type()
            if kind == "HEARTBEAT" and msg.type != mav.MAV_TYPE_GCS:
                if not self.connected:
                    self._conn.target_system, self._conn.target_component = self.system_id, msg.get_srcComponent()
                    with self._send_lock:  # ask the autopilot to stream position and status
                        self._conn.mav.request_data_stream_send(
                            self.system_id, msg.get_srcComponent(), mav.MAV_DATA_STREAM_ALL, 4, 1)
                self.last_heartbeat = time.monotonic()
                armed = bool(msg.base_mode & mav.MAV_MODE_FLAG_SAFETY_ARMED)
                self.telemetry["flight_state"] = "armed" if armed else "disarmed"
            elif kind == "GLOBAL_POSITION_INT":
                self.telemetry.update(latitude=msg.lat / 1e7, longitude=msg.lon / 1e7,
                                      altitude=msg.relative_alt / 1000,
                                      speed=math.hypot(msg.vx, msg.vy) / 100)
                if msg.hdg != 65535:
                    self.telemetry["heading"] = msg.hdg / 100
            elif kind == "SYS_STATUS" and msg.battery_remaining >= 0:
                self.telemetry["battery_level"] = msg.battery_remaining

    def close(self) -> None:
        self._stop.set()
        self._thread.join(timeout=3)
        if self._conn:
            self._conn.close()

    def _long(self, command: int, *params: float, wait: bool = True) -> None:
        values = list(params) + [0] * (7 - len(params))
        with self._send_lock:
            self._conn.mav.command_long_send(self.system_id, self._conn.target_component, command, 0, *values)

    def _guided(self) -> None:
        mapping = self._conn.mode_mapping() or {}
        if "GUIDED" not in mapping:
            raise CommandError("GUIDED mode is not available on this autopilot")
        with self._send_lock:
            self._conn.set_mode(mapping["GUIDED"])

    def command(self, name: str, p: dict) -> str:
        if not self.connected:
            raise CommandError("No MAVLink heartbeat from the vehicle")
        if name == "takeoff":
            altitude = float(p.get("altitude", 10))
            if not 2 <= altitude <= MAX_ALTITUDE:
                raise CommandError(f"Altitude must be 2-{MAX_ALTITUDE:.0f} m")
            self._guided()
            time.sleep(0.5)
            self._long(mav.MAV_CMD_COMPONENT_ARM_DISARM, 1)
            time.sleep(1.0)
            self._long(mav.MAV_CMD_NAV_TAKEOFF, 0, 0, 0, 0, 0, 0, altitude)
        elif name in ("land", "emergency_land"):
            self._long(mav.MAV_CMD_NAV_LAND)
        elif name == "return_home":
            self._long(mav.MAV_CMD_NAV_RETURN_TO_LAUNCH)
        elif name in ("move", "stop"):
            north, east, up = (float(p.get(k, 0)) if name == "move" else 0.0 for k in ("north", "east", "up"))
            if max(abs(north), abs(east), abs(up)) > 50:
                raise CommandError("Real movements are limited to 50 m per command")
            self._guided()
            with self._send_lock:
                self._conn.mav.set_position_target_local_ned_send(
                    0, self.system_id, self._conn.target_component, mav.MAV_FRAME_LOCAL_OFFSET_NED,
                    0b0000111111111000, north, east, -up, 0, 0, 0, 0, 0, 0, 0, 0)
        elif name == "goto":
            self._guided()
            with self._send_lock:
                self._conn.mav.set_position_target_global_int_send(
                    0, self.system_id, self._conn.target_component, mav.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT,
                    0b0000111111111000, int(float(p["latitude"]) * 1e7), int(float(p["longitude"]) * 1e7),
                    self.telemetry.get("altitude", 10), 0, 0, 0, 0, 0, 0, 0, 0)
        elif name == "gimbal":
            self._long(mav.MAV_CMD_DO_MOUNT_CONTROL, float(p.get("pitch", 0)), 0, float(p.get("yaw", 0)),
                       0, 0, 0, mav.MAV_MOUNT_MODE_MAVLINK_TARGETING)
        elif name in ("spotlight", "siren"):
            relay = {"spotlight": 0, "siren": 1}[name]
            self._long(mav.MAV_CMD_DO_SET_RELAY, relay, 1 if p.get("on", True) else 0)
        else:
            raise CommandError("This command is not supported for real vehicles")
        return f"{name.replace('_', ' ')} sent to vehicle (check telemetry to confirm execution)"
