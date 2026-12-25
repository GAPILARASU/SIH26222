"""
esp32_link.py - SIH 26007
Real hardware link to the ESP32 sensor/actuator node over WiFi (TCP).

Replaces faked ultrasonic + speed data with:
  - REAL distance from the HC-SR04 ultrasonic sensor on the toy truck
  - a REAL derived closing speed, computed as the rate of change of
    successive distance samples (range-rate) -- the same principle an
    automotive radar uses to report closing velocity, just derived in
    software here since there's no separate wheel encoder/speed sensor.

Also sends LED / buzzer / brake-servo commands back to the ESP32 based
on the risk status computed by edge_ai.py.

Runs a background thread that keeps the TCP connection alive, reconnecting
automatically if the ESP32 resets or WiFi drops -- callers just call
get_live_sensors() / send_actuation() and never touch the socket directly.
"""
import json
import socket
import threading
import time
from collections import deque

ESP32_HOST = "192.168.1.100"   # <-- set this to the IP the ESP32 printed on boot
ESP32_PORT = 3333

RECONNECT_DELAY_S = 2.0
STALE_AFTER_S = 1.0

_lock = threading.Lock()
_latest = {"distance_cm": None, "received_at": 0.0}
_sock = None
_running = True

_history = deque(maxlen=8)   # (timestamp, distance_m) samples for range-rate speed
_speed_ema = 0.0
_SPEED_EMA_ALPHA = 0.30      # smooths ultrasonic sensor jitter


def _connect():
    global _sock
    try:
        s = socket.create_connection((ESP32_HOST, ESP32_PORT), timeout=2.0)
        s.settimeout(0.5)
        _sock = s
        print(f"[esp32_link] Connected to ESP32 at {ESP32_HOST}:{ESP32_PORT}")
        return True
    except OSError as e:
        print(f"[esp32_link] Connect failed ({e}); retrying in {RECONNECT_DELAY_S}s")
        _sock = None
        return False


def _update_speed_estimate(distance_m, now):
    """Closing speed = -d(distance)/dt, smoothed with an EMA. Positive
    means the truck is approaching whatever the ultrasonic beam is
    pointed at; this is the real number get_live_sensors() reports as
    'speed' -- there is no faked value here."""
    global _speed_ema
    _history.append((now, distance_m))
    if len(_history) < 2:
        return
    t0, d0 = _history[0]
    t1, d1 = _history[-1]
    dt = t1 - t0
    if dt <= 0.05:
        return
    closing_speed_ms = max(0.0, (d0 - d1) / dt)
    closing_speed_kmh = closing_speed_ms * 3.6
    _speed_ema = (_SPEED_EMA_ALPHA * closing_speed_kmh) + (1 - _SPEED_EMA_ALPHA) * _speed_ema


def _reader_loop():
    global _sock
    buf = ""
    while _running:
        if _sock is None:
            if not _connect():
                time.sleep(RECONNECT_DELAY_S)
                continue
        try:
            chunk = _sock.recv(256)
            if not chunk:
                raise OSError("connection closed by ESP32")
            buf += chunk.decode("utf-8", errors="ignore")
            while "\n" in buf:
                line, buf = buf.split("\n", 1)
                line = line.strip()
                if not line:
                    continue
                try:
                    payload = json.loads(line)
                except json.JSONDecodeError:
                    continue
                dist_cm = payload.get("distance_cm")
                now = time.time()
                with _lock:
                    _latest["distance_cm"] = dist_cm
                    _latest["received_at"] = now
                if dist_cm is not None and dist_cm > 0:
                    _update_speed_estimate(dist_cm / 100.0, now)
        except socket.timeout:
            continue
        except OSError as e:
            print(f"[esp32_link] Read error ({e}); reconnecting")
            try:
                _sock.close()
            except OSError:
                pass
            _sock = None
            time.sleep(RECONNECT_DELAY_S)


_thread = threading.Thread(target=_reader_loop, daemon=True)
_thread.start()


def get_live_sensors():
    """Same telemetry shape sensor_engine.get_live_sensors() uses, but
    distance and speed are real. Visibility/fog are left for the caller
    to fill in from the MATLAB vision pipeline (see hardware_bridge.py) --
    the ultrasonic sensor has no opinion on fog."""
    with _lock:
        dist_cm = _latest["distance_cm"]
        age = time.time() - _latest["received_at"]

    if dist_cm is None or dist_cm <= 0 or age > STALE_AFTER_S:
        return {
            "speed": 0.0,
            "distance": 999.0,
            "source": "ESP32 LINK - NO SIGNAL",
            "timestamp": time.time(),
        }

    return {
        "speed": round(_speed_ema, 1),
        "distance": round(dist_cm / 100.0, 2),
        "source": "ESP32 ULTRASONIC (LIVE)",
        "timestamp": time.time(),
    }


_command_lock = threading.Lock()


def send_actuation(status):
    """Maps a risk status (SAFE/WARNING/CRITICAL) to LED colour, buzzer
    urgency (pitch + beep rate), and brake-servo angle, and pushes it to
    the ESP32. Buzzer "volume" on a passive buzzer isn't independently
    controllable in software, so urgency is conveyed the way real alarm
    systems do it: higher pitch + faster beep rate = more urgent, up to
    a continuous tone at CRITICAL."""
    if status == "CRITICAL":
        cmd = {"led": "red", "buzzer_on": True, "buzzer_freq": 2200, "blink_ms": 110, "brake_angle": 90}
    elif status == "WARNING":
        cmd = {"led": "yellow", "buzzer_on": True, "buzzer_freq": 1200, "blink_ms": 450, "brake_angle": 35}
    else:
        cmd = {"led": "green", "buzzer_on": False, "buzzer_freq": 800, "blink_ms": 800, "brake_angle": 0}

    line = (json.dumps(cmd) + "\n").encode("utf-8")
    with _command_lock:
        if _sock is not None:
            try:
                _sock.sendall(line)
            except OSError:
                pass  # reader thread will notice the drop and reconnect


def shutdown():
    global _running
    _running = False
