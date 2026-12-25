"""
hardware_bridge.py - SIH 26007
Standalone process that ties the REAL ESP32 ultrasonic sensor and the
REAL MATLAB-computed visibility metric into edge_ai's risk engine, then
pushes the result out to two places:

  1. The ESP32 (LED / buzzer / brake actuation) via esp32_link.send_actuation()
  2. hardware_telemetry.json -- read by hud_display_synchronized.py, which
     overlays these real numbers on top of the simulated control-room feed
     whenever this bridge is running and its output is fresh.

Deliberately does NOT touch shared_vehicle_state.json: the control room
rewrites that file wholesale at ~60Hz, so anything this bridge wrote there
would be clobbered within a frame or two. Writing to its own file and
letting the HUD merge is the race-free way to do this.

edge_ai.assess_safety() returns keys named ttc/stopping_distance/
required_gap/safety_margin, but the HUD reads ttc_s/stopping_distance_m/
required_gap_m/safety_margin_m -- that mismatch is translated once, here,
so nothing downstream needs to change.

Run this alongside run_all.bat once the toy truck's ESP32 is powered and
live_camera_dehazing.m is running. If the ESP32 isn't reachable yet, it
keeps retrying quietly (via esp32_link) instead of crashing the demo.
"""
import json
import os
import time

import esp32_link
from edge_ai import assess_safety

VISION_METRICS_FILE = "vision_metrics.json"   # written by live_camera_dehazing.m
OUTPUT_FILE = "hardware_telemetry.json"       # read by hud_display_synchronized.py
LOOP_HZ = 10


def _read_vision_metrics():
    try:
        with open(VISION_METRICS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data.get("visibility_index", 100.0)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return 100.0  # assume clear visibility if MATLAB isn't running yet


def _write_output(telemetry, result):
    safety_out = {
        "status": result["status"],
        "action": result["action"],
        "ttc_s": result["ttc"],
        "stopping_distance_m": result["stopping_distance"],
        "required_gap_m": result["required_gap"],
        "safety_margin_m": result["safety_margin"],
        "confidence": result["confidence"],
        "reason": result["reason"],
    }
    state = {
        "timestamp": time.time(),
        "speed_kmh": telemetry["speed"],
        "distance_m": telemetry["distance"],
        "visibility_index": telemetry.get("visibility_index", 100.0),
        "sensor_source": telemetry.get("source", "ESP32 LINK"),
        "safety": safety_out,
    }
    tmp = OUTPUT_FILE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2)
        os.replace(tmp, OUTPUT_FILE)
    except OSError as e:
        # On Windows, os.replace() targeting a file the HUD (or antivirus,
        # or a sync client) happens to have open at that exact instant can
        # raise a transient PermissionError/WinError 32. This used to be
        # uncaught here, which killed the ENTIRE bridge process on the
        # first unlucky collision -- at 10 writes/second that's not a rare
        # event, it's basically inevitable within a few minutes. Skipping
        # this one write and trying again next loop costs nothing; crashing
        # the whole bridge over it costs the whole demo.
        print(f"[hardware_bridge] Skipped one write ({e}); will retry next loop.")


def main():
    print("[hardware_bridge] Running. Ctrl+C to stop.")
    period = 1.0 / LOOP_HZ
    loop_count = 0
    while True:
        loop_start = time.time()

        try:
            telemetry = esp32_link.get_live_sensors()
            telemetry["visibility_index"] = _read_vision_metrics()

            result = assess_safety(telemetry)
            esp32_link.send_actuation(result["status"])
            _write_output(telemetry, result)

            loop_count += 1
            if loop_count % (LOOP_HZ * 5) == 0:  # heartbeat every ~5s
                print(f"[hardware_bridge] alive -- dist={telemetry['distance']:.2f}m "
                      f"speed={telemetry['speed']:.1f}km/h status={result['status']}")
        except Exception as e:
            # A single bad iteration (a malformed reading, a one-off file
            # error not already caught in _write_output, etc.) must never
            # take down the whole bridge -- print it and keep going. This
            # is what used to be missing: main() only caught
            # KeyboardInterrupt, so ANY other exception here silently
            # ended the process with no visible trace once its console
            # window closed.
            print(f"[hardware_bridge] Error in loop (continuing): {e}")

        elapsed = time.time() - loop_start
        time.sleep(max(0.0, period - elapsed))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        esp32_link.shutdown()
        print("\n[hardware_bridge] Stopped.")
