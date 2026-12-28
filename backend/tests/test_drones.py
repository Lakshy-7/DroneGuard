import socket
import subprocess
import sys
import time
from pathlib import Path

import pytest

from app.core.config import settings
from app.drone.manager import drones
from app.drone.mavlink_adapter import MavlinkLink
from app.drone.simulator import CommandError, SimulatedDrone


def run(sim, seconds):
    for _ in range(seconds):
        sim.step(1.0)


def test_simulator_flight():
    sim = SimulatedDrone(32.57, 75.12)
    with pytest.raises(CommandError):
        sim.command("move", {"north": 10})
    sim.command("takeoff", {"altitude": 20})
    run(sim, 10)
    assert sim.state == "hovering" and sim.altitude == pytest.approx(20)
    sim.command("move", {"north": 40})
    run(sim, 10)
    assert sim.lat > 32.57 and sim.state == "hovering" and sim.battery < 100
    with pytest.raises(CommandError):
        sim.command("goto", {"latitude": 33.5, "longitude": 75.12})  # geofence
    sim.command("return_home", {})
    run(sim, 10)
    sim.command("land", {})
    run(sim, 12)
    assert sim.state == "landed" and sim.altitude == 0


def test_drone_api(client, admin, operator, viewer):
    body = {"drone_code": "T-1", "name": "Test drone"}
    assert client.post("/api/drones", headers=operator, json=body).status_code == 403
    drone = client.post("/api/drones", headers=admin, json=body).json()
    url = f"/api/drones/{drone['id']}"
    takeoff = {"command": "takeoff", "params": {"altitude": 15}}
    assert client.post(url + "/commands", headers=operator, json=takeoff).status_code == 409  # offline
    assert client.post(url + "/connect", headers=operator).json()["status"] == "online"
    assert client.post(url + "/commands", headers=viewer, json=takeoff).status_code == 403
    sent = client.post(url + "/commands", headers=operator, json=takeoff).json()
    assert sent["simulated"] and "SIMULATED" in sent["message"]
    for _ in range(10):
        drones.tick(1.0)
    current = client.get("/api/drones", headers=viewer).json()[0]
    assert current["altitude"] > 10 and current["simulated"]
    assert client.get(url + "/telemetry", headers=viewer).json()
    assert client.post(url + "/disconnect", headers=operator).status_code == 409  # airborne
    assert client.delete(url, headers=admin).status_code == 409


def test_real_drone_commands_are_gated(client, admin, operator, monkeypatch):
    drone = client.post("/api/drones", headers=admin, json={
        "drone_code": "REAL-1", "name": "Real", "mode": "mavlink", "connection_string": "udp:127.0.0.1:14599"}).json()
    url = f"/api/drones/{drone['id']}"
    body = {"command": "takeoff", "params": {"altitude": 5}}
    assert client.post(url + "/connect", headers=operator).status_code == 403
    assert client.post(url + "/commands", headers=admin, json=body).status_code == 403
    monkeypatch.setattr(settings, "ENABLE_REAL_DRONE_COMMANDS", True)
    assert client.post(url + "/commands", headers=operator, json=body).status_code == 403
    assert client.post(url + "/commands", headers=admin, json=body).status_code == 428
    confirmed = {**body, "confirm": True, "confirmation_text": "REAL-1"}
    assert client.post(url + "/commands", headers=admin, json=confirmed).status_code == 409  # not connected


def test_mavlink_adapter_against_stub_vehicle():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    link = MavlinkLink(f"udpin:127.0.0.1:{port}", 1)
    script = Path(__file__).resolve().parents[2] / "scripts" / "fake_vehicle.py"
    vehicle = subprocess.Popen([sys.executable, str(script), f"udpout:127.0.0.1:{port}"],
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        deadline = time.time() + 15
        while time.time() < deadline and not (link.connected and "latitude" in link.telemetry):
            time.sleep(0.2)
        assert link.connected, link.error
        assert link.telemetry["latitude"] == pytest.approx(32.5701)
        assert link.telemetry["battery_level"] == 87
        link.command("takeoff", {"altitude": 12})
        deadline = time.time() + 10
        while time.time() < deadline and link.telemetry.get("altitude") != 12:
            time.sleep(0.2)
        assert link.telemetry["altitude"] == 12 and link.telemetry["flight_state"] == "armed"
        with pytest.raises(CommandError):
            link.command("move", {"north": 500})
    finally:
        vehicle.kill()
        link.close()
