"""Physics-light drone simulator. Everything it produces is SIMULATED data."""
import math

METRES_PER_DEGREE = 111_320.0
MAX_ALTITUDE = 120.0
MAX_RANGE = 2000.0


class CommandError(ValueError):
    pass


def offset(lat: float, lng: float, north: float, east: float) -> tuple[float, float]:
    return (lat + north / METRES_PER_DEGREE,
            lng + east / (METRES_PER_DEGREE * math.cos(math.radians(lat))))


def distance(a_lat, a_lng, b_lat, b_lng) -> float:
    north = (b_lat - a_lat) * METRES_PER_DEGREE
    east = (b_lng - a_lng) * METRES_PER_DEGREE * math.cos(math.radians(a_lat))
    return math.hypot(north, east)


class SimulatedDrone:
    def __init__(self, lat: float, lng: float, battery: float = 100.0) -> None:
        self.lat, self.lng = lat, lng
        self.home = (lat, lng)
        self.altitude, self.heading, self.speed = 0.0, 0.0, 0.0
        self.battery = battery
        self.state = "landed"  # landed|taking_off|hovering|moving|tracking|returning|landing
        self.target_alt = 0.0
        self.target: tuple[float, float] | None = None
        self.track_centre: tuple[float, float] | None = None
        self._orbit = 0.0
        self.gimbal = {"pitch": 0.0, "yaw": 0.0}
        self.spotlight = self.siren = False

    @property
    def airborne(self) -> bool:
        return self.state != "landed"

    def _need_air(self) -> None:
        if not self.airborne or self.state == "landing":
            raise CommandError("The drone must be airborne for this command")

    def command(self, name: str, p: dict) -> str:
        if name == "takeoff":
            if self.airborne:
                raise CommandError("Already airborne")
            if self.battery < 25:
                raise CommandError("Battery below 25%: take-off refused")
            altitude = float(p.get("altitude", 20))
            if not 2 <= altitude <= MAX_ALTITUDE:
                raise CommandError(f"Altitude must be 2-{MAX_ALTITUDE:.0f} m")
            self.home, self.target_alt, self.state = (self.lat, self.lng), altitude, "taking_off"
        elif name in ("land", "emergency_land"):
            if not self.airborne:
                raise CommandError("Already on the ground")
            self.target, self.track_centre, self.target_alt, self.state = None, None, 0.0, "landing"
            self.emergency = name == "emergency_land"
        elif name == "move":
            self._need_air()
            north, east, up = (float(p.get(k, 0)) for k in ("north", "east", "up"))
            if max(abs(north), abs(east), abs(up)) > 200:
                raise CommandError("Each movement is limited to 200 m")
            base = self.target or (self.lat, self.lng)
            goal = offset(*base, north, east)
            if distance(*self.home, *goal) > MAX_RANGE:
                raise CommandError("Geofence: destination is more than 2 km from home")
            self.target, self.track_centre = goal, None
            self.target_alt = min(MAX_ALTITUDE, max(2.0, self.target_alt + up))
            self.state = "moving"
        elif name == "goto":
            self._need_air()
            goal = (float(p["latitude"]), float(p["longitude"]))
            if distance(*self.home, *goal) > MAX_RANGE:
                raise CommandError("Geofence: destination is more than 2 km from home")
            self.target, self.track_centre, self.state = goal, None, "moving"
        elif name == "return_home":
            self._need_air()
            self.target, self.track_centre, self.state = self.home, None, "returning"
        elif name == "track":
            self._need_air()
            self.track_centre = (float(p.get("latitude", self.lat)), float(p.get("longitude", self.lng)))
            if distance(*self.home, *self.track_centre) > MAX_RANGE:
                raise CommandError("Geofence: target is more than 2 km from home")
            self.target, self.state = None, "tracking"
        elif name == "stop":
            self._need_air()
            self.target, self.track_centre, self.state = None, None, "hovering"
        elif name == "gimbal":
            self.gimbal = {"pitch": max(-90.0, min(30.0, float(p.get("pitch", 0)))),
                           "yaw": max(-180.0, min(180.0, float(p.get("yaw", 0))))}
        elif name in ("spotlight", "siren"):
            setattr(self, name, bool(p.get("on", True)))
        else:
            raise CommandError("Unknown command")
        return f"SIMULATED {name.replace('_', ' ')} accepted"

    def _steer(self, goal, dt: float, speed: float) -> bool:
        gap = distance(self.lat, self.lng, *goal)
        if gap < 0.5:
            self.lat, self.lng = goal
            return True
        north = (goal[0] - self.lat) * METRES_PER_DEGREE
        east = (goal[1] - self.lng) * METRES_PER_DEGREE * math.cos(math.radians(self.lat))
        self.heading = math.degrees(math.atan2(east, north)) % 360
        step = min(speed * dt, gap)
        self.lat, self.lng = offset(self.lat, self.lng, north / gap * step, east / gap * step)
        self.speed = speed
        return False

    def step(self, dt: float) -> None:
        self.speed = 0.0
        if self.state == "landed":
            self.battery = min(100.0, self.battery + 0.2 * dt)  # charging on the pad
            return
        self.battery = max(0.0, self.battery - 0.05 * dt)
        rate = (5.0 if getattr(self, "emergency", False) and self.state == "landing" else 2.5) * dt
        delta = self.target_alt - self.altitude
        self.altitude += max(-rate, min(rate, delta))
        if self.state == "taking_off" and abs(self.target_alt - self.altitude) < 0.1:
            self.state = "hovering"
        elif self.state == "landing" and self.altitude <= 0.05:
            self.altitude, self.state, self.emergency = 0.0, "landed", False
        elif self.state in ("moving", "returning") and self.target:
            if self._steer(self.target, dt, 8.0):
                self.target, self.state = None, "hovering"
        elif self.state == "tracking" and self.track_centre:
            self._orbit += 0.2 * dt
            self._steer(offset(*self.track_centre, 25 * math.cos(self._orbit), 25 * math.sin(self._orbit)),
                        dt, 8.0)
        if self.battery < 15 and self.state not in ("landing", "landed"):
            self.target, self.track_centre, self.target_alt, self.state = None, None, 0.0, "landing"
