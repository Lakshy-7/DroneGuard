# Drones

## Simulator (default)
Register a drone with mode *Simulated*, press **Connect**, then use take off, move, land, return home,
emergency land, gimbal, spotlight, siren and auto-track (orbits a simulated point; it does not follow
camera detections). Geofence 2 km, ceiling 120 m, take-off refused below 25% battery, automatic landing
below 15%. All of it is labelled SIMULATED.

## MAVLink (real vehicle or SITL)
Connection examples: `udpin:127.0.0.1:14550` (SITL), `tcp:127.0.0.1:5760`, `COM5`.
Commands follow ArduPilot conventions (GUIDED mode). PX4 needs adaptation.

Software-only try-out: register `udpin:127.0.0.1:14550`, Connect, then run
`python scripts/fake_vehicle.py`. This stub only emits telemetry and echoes a few commands.

**Safety gates for real commands:** `ENABLE_REAL_DRONE_COMMANDS=true`, administrator role, and typing the
drone ID for every command. The adapter has only been tested against the stub. Validate in SITL, then
bench-test with propellers removed, keep an RC transmitter override, and obtain regulatory approval.
Spotlight and siren map to relay 0 and 1: confirm your wiring. Drone video is added as a camera
(type *Drone video feed*) using the vehicle's RTSP or UDP URL.
