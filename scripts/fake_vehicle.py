"""Minimal MAVLink heartbeat/position emitter for trying the 'mavlink' drone mode without hardware.
This is NOT a flight simulator; use ArduPilot SITL to validate flight behaviour."""
import os
import sys
import time

os.environ["MAVLINK20"] = "1"
from pymavlink import mavutil  # noqa: E402

url = sys.argv[1] if len(sys.argv) > 1 else "udpout:127.0.0.1:14550"
link = mavutil.mavlink_connection(url, source_system=1)
m = mavutil.mavlink
print(f"Sending fake vehicle telemetry to {url}; Ctrl+C to stop")
armed, altitude = 0, 0
while True:
    link.mav.heartbeat_send(m.MAV_TYPE_QUADROTOR, m.MAV_AUTOPILOT_ARDUPILOTMEGA,
                            m.MAV_MODE_FLAG_CUSTOM_MODE_ENABLED | armed, 4, m.MAV_STATE_ACTIVE)
    link.mav.global_position_int_send(0, int(32.5701e7), int(75.1201e7), 0, altitude, 0, 0, 0, 9000)
    link.mav.sys_status_send(0, 0, 0, 0, 12000, -1, 87, 0, 0, 0, 0, 0, 0)
    while msg := link.recv_match(blocking=False):
        if msg.get_type() == "COMMAND_LONG":
            print("received command", msg.command, "param7", msg.param7)
            if msg.command == m.MAV_CMD_COMPONENT_ARM_DISARM:
                armed = m.MAV_MODE_FLAG_SAFETY_ARMED if msg.param1 else 0
            elif msg.command == m.MAV_CMD_NAV_TAKEOFF:
                altitude = int(msg.param7 * 1000)
            elif msg.command == m.MAV_CMD_NAV_LAND:
                altitude, armed = 0, 0
    time.sleep(0.5)
