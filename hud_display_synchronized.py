import os
import sys
import json
import time
import socket
import threading
import io
import pygame

# Fast OpenCV decoder fallback check
try:
    import cv2
    import numpy as np
    HAS_OPENCV = True
except ImportError:
    HAS_OPENCV = False

STATE_FILE = "shared_vehicle_state.json"
HW_STATE_FILE = "hardware_telemetry.json"   # written by hardware_bridge.py

pygame.init()

# --- Optimized Video Feed Geometry (640x360 16:9 Widescreen) ---
CAM_IMG_W, CAM_IMG_H = 640, 360
CAM_PANEL_W, CAM_PANEL_H = CAM_IMG_W + 30, CAM_IMG_H + 70
CAM_IMG_OFFSET = 15
CAM_Y = 54

ROW_SPACING = 20
FLEET_ROW_SPACING = 18
DETAILS_H = 160
BOTTOM_H = 62

MIN_WIDTH, MIN_HEIGHT = 900, 910
WIDTH, HEIGHT = 1100, 950

screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)
pygame.display.set_caption("SIH 26007 - Driver HUD | RAM-Synchronized Fleet Telemetry")
clock = pygame.time.Clock()

DARK_BG = (12, 17, 22)
PANEL = (24, 32, 42)
WHITE = (240, 240, 240)
GRAY = (145, 150, 160)
GREEN = (40, 220, 120)
YELLOW = (245, 190, 30)
RED = (245, 55, 55)
CYAN = (50, 190, 230)
ORANGE = (245, 150, 50)
LIGHT_GRAY = (190, 195, 205)

font_title = pygame.font.SysFont("Arial", 22, bold=True)
font_big = pygame.font.SysFont("Arial", 26, bold=True)
font_mid = pygame.font.SysFont("Arial", 16, bold=True)
font_small = pygame.font.SysFont("Consolas", 13)
font_tiny = pygame.font.SysFont("Consolas", 12)

last_state = {}
last_state_time = 0.0
last_hw_state = {}
last_hw_time = 0.0
cam_surface = None

def live_socket_receiver():
    """High-speed background socket handler with optimized buffer tuning."""
    global cam_surface
    while True:
        try:
            client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            # Restrict socket receive buffer size to prevent frame queuing/latency buildup
            client.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
            client.connect(('127.0.0.1', 5007))
            print("[HUD Stream] Connected to MATLAB streaming engine.")
            
            while True:
                header = b''
                while len(header) < 4:
                    packet = client.recv(4 - len(header))
                    if not packet:
                        raise socket.error("Header disconnected.")
                    header += packet
                
                payload_size = int.from_bytes(header, byteorder='little')
                
                chunks = []
                bytes_received = 0
                while bytes_received < payload_size:
                    need = payload_size - bytes_received
                    packet = client.recv(min(need, 65536))
                    if not packet:
                        raise socket.error("Payload dropped.")
                    chunks.append(packet)
                    bytes_received += len(packet)
                
                jpeg_bytes = b''.join(chunks)
                
                # Fast decoding path using OpenCV or standard Pygame BytesIO
                if HAS_OPENCV:
                    nparr = np.frombuffer(jpeg_bytes, np.uint8)
                    frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                    if frame is not None:
                        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                        frame = cv2.resize(frame, (CAM_IMG_W, CAM_IMG_H))
                        cam_surface = pygame.image.frombuffer(frame.tobytes(), (CAM_IMG_W, CAM_IMG_H), "RGB")
                else:
                    byte_stream = io.BytesIO(jpeg_bytes)
                    temp_surface = pygame.image.load(byte_stream, "JPG")
                    if temp_surface:
                        cam_surface = pygame.transform.scale(temp_surface, (CAM_IMG_W, CAM_IMG_H)).convert()
                    
        except (socket.error, Exception):
            time.sleep(0.5)

threading.Thread(target=live_socket_receiver, daemon=True).start()

def recompute_layout():
    global cam_x, details_y, bottom_y
    cam_x = max(18, (WIDTH - CAM_PANEL_W) // 2)
    details_y = CAM_Y + CAM_PANEL_H + 14
    bottom_y = details_y + DETAILS_H + 14

def read_state():
    global last_state, last_state_time
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            state = json.load(f)
        last_state = state
        last_state_time = state.get("timestamp", time.time())
        return state
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return last_state

def read_hardware_state():
    """Reads hardware_bridge.py's output. Returns {} (never None) if the
    bridge has never run -- last_hw_time then stays at 0.0, which makes
    the staleness check below correctly treat it as "no live hardware"
    without needing a separate has-ever-connected flag."""
    global last_hw_state, last_hw_time
    try:
        with open(HW_STATE_FILE, "r", encoding="utf-8") as f:
            hw = json.load(f)
        last_hw_state = hw
        last_hw_time = hw.get("timestamp", time.time())
        return hw
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return last_hw_state

def risk_color(status):
    if status == "CRITICAL":
        return RED
    if status == "WARNING":
        return YELLOW
    return GREEN

def text(txt, pos, font=font_small, color=WHITE):
    screen.blit(font.render(str(txt), True, color), pos)

def draw_camera():
    pygame.draw.rect(screen, PANEL, (cam_x, CAM_Y, CAM_PANEL_W, CAM_PANEL_H), border_radius=10)
    text("LIVE VISION / RAM STREAM INTERFACE", (cam_x + 18, CAM_Y + 16), font_mid, CYAN)
    img_x, img_y = cam_x + CAM_IMG_OFFSET, CAM_Y + 55
    
    if cam_surface is not None:
        screen.blit(cam_surface, (img_x, img_y))
    else:
        pygame.draw.rect(screen, (45, 50, 58), (img_x, img_y, CAM_IMG_W, CAM_IMG_H), border_radius=6)
        text("Awaiting Active Memory Socket (Launch MATLAB Engine)...", 
             (img_x + CAM_IMG_W // 2 - 210, img_y + CAM_IMG_H // 2), font_mid, GRAY)

def draw_details(state):
    panel = pygame.Rect(18, details_y, WIDTH - 36, DETAILS_H)
    pygame.draw.rect(screen, PANEL, panel, border_radius=8)
    text("HAUL-101 DRIVER HUD", (panel.left + 14, panel.top + 8), font_small, CYAN)

    haul = state.get("haul_vehicle", {})
    target = state.get("excavator", {})
    decision = state.get("safety", {})
    others = state.get("other_vehicles", [])

    speed = haul.get("speed_kmh", 0.0)
    distance = state.get("distance_m", 0.0)
    ttc = decision.get("ttc_s", 0.0)
    stop = decision.get("stopping_distance_m", 0.0)
    gap = decision.get("required_gap_m", 0.0)
    margin = decision.get("safety_margin_m", 0.0)
    visibility = state.get("visibility_index", 0)
    status = decision.get("status", "SAFE")

    # --- Real hardware overlay ---------------------------------------
    # If hardware_bridge.py is alive and its output is fresh, HAUL-101's
    # own speed/distance/visibility/risk come from the REAL ultrasonic
    # sensor + real MATLAB visibility metric instead of the simulated
    # control-room feed. Other vehicles and the pit map stay simulated
    # (no hardware exists for them), so only these fields are overridden.
    hw = read_hardware_state()
    hw_age = time.time() - last_hw_time
    using_hw = hw_age < 1.5
    if using_hw:
        speed = hw.get("speed_kmh", speed)
        distance = hw.get("distance_m", distance)
        visibility = hw.get("visibility_index", visibility)
        hw_safety = hw.get("safety", {})
        decision = hw_safety
        ttc = hw_safety.get("ttc_s", ttc)
        stop = hw_safety.get("stopping_distance_m", stop)
        gap = hw_safety.get("required_gap_m", gap)
        margin = hw_safety.get("safety_margin_m", margin)
        status = hw_safety.get("status", status)

    text("LIVE HARDWARE" if using_hw else "SIMULATED FEED",
         (panel.right - 300, panel.top + 8), font_tiny,
         GREEN if using_hw else GRAY)

    left_col = [
        ("SPEED", f"{speed:.1f} km/h"),
        ("TARGET", target.get("id", "EXCAV-204")),
        ("SEPARATION", f"{distance:.1f} m" if distance < 900 else "CLEAR"),
        ("TTC", f"{ttc:.1f} s" if ttc < 90 else "N/A"),
    ]
    right_col = [
        ("STOPPING", f"{stop:.1f} m"),
        ("REQ. GAP", f"{gap:.1f} m"),
        ("MARGIN", f"{margin:+.1f} m" if distance < 900 else "N/A"),
        ("VISIBILITY", f"{visibility:.0f}%"),
    ]
    y0 = panel.top + 26
    for i, ((lab1, val1), (lab2, val2)) in enumerate(zip(left_col, right_col)):
        row_y = y0 + i * ROW_SPACING
        text(f"{lab1:<11}", (panel.left + 14, row_y), font_tiny, GRAY)
        text(val1, (panel.left + 118, row_y), font_small, WHITE)
        text(f"{lab2:<11}", (panel.left + 250, row_y), font_tiny, GRAY)
        text(val2, (panel.left + 350, row_y), font_small, WHITE)

    banner = pygame.Rect(panel.right - 190, panel.top + 8, 172, 66)
    col = risk_color(status)
    pygame.draw.rect(screen, col, banner, border_radius=6)
    text(status, (banner.left + 10, banner.top + 6), font_big, (0, 0, 0))
    text(decision.get("action", "CONTINUE"), (banner.left + 10, banner.top + 36), font_tiny, (0, 0, 0))

    fleet_y = y0 + len(left_col) * ROW_SPACING + 6
    fleet_colors = {"HAUL-102": ORANGE, "SCOUT-303": LIGHT_GRAY, "TRUCK-02": ORANGE, "TRUCK-03": CYAN}
    parts = []
    for veh in others:
        vid = veh.get("id", "?")
        vspeed = veh.get("speed_kmh", 0.0)
        moving = "MOVING" if vspeed > 0.1 else "IDLE"
        parts.append((f"{vid} {vspeed:.1f}km/h {moving}", fleet_colors.get(vid, WHITE)))
    fx = panel.left + 14
    text("FLEET:", (fx, fleet_y), font_tiny, CYAN)
    fx += 55
    for label, col2 in parts:
        text(label, (fx, fleet_y), font_tiny, col2)
        fx += len(label) * 7 + 22

    source = hw.get("sensor_source", "ESP32 LINK") if using_hw else state.get("sensor_source", "CONTROL ROOM")
    age = time.time() - last_state_time
    text(f"SYNC: {'ONLINE' if age < 1.5 else 'STALE'}  {source}",
         (panel.left + 14, panel.bottom - 18), font_tiny, GREEN if age < 1.5 else RED)

def draw_bottom(state):
    pygame.draw.rect(screen, (18, 23, 30), (18, bottom_y, WIDTH - 36, BOTTOM_H), border_radius=8)
    haul = state.get("haul_vehicle", {})
    control = state.get("control", {})
    text("SYNCHRONIZED CONTROL", (32, bottom_y + 8), font_small, CYAN)
    text(f"Throttle: {control.get('throttle', 0):+.2f}", (230, bottom_y + 10), font_tiny)
    text(f"Brake: {'ON' if control.get('brake', False) else 'OFF'}", (370, bottom_y + 10),
         font_tiny, RED if control.get("brake") else GREEN)
    text("W/A/S/D = move in simulation window", (32, bottom_y + 34), font_tiny, WHITE)
    text(f"Position: ({haul.get('x', 0):.1f}, {haul.get('y', 0):.1f}) m",
         (560, bottom_y + 34), font_tiny, GRAY)

def main():
    global WIDTH, HEIGHT, screen
    running = True
    while running:
        state = read_state()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.VIDEORESIZE:
                WIDTH = max(MIN_WIDTH, event.w)
                HEIGHT = max(MIN_HEIGHT, event.h)
                screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.RESIZABLE)

        recompute_layout()

        screen.fill(DARK_BG)
        text("SIH 26007 | REAL-TIME DRIVER SAFETY HUD", (18, 16), font_title)
        draw_camera()
        draw_details(state)
        draw_bottom(state)
        pygame.display.flip()
        clock.tick(60)

    pygame.quit()
    sys.exit()

if __name__ == "__main__":
    main()