import array
import json
import math
import os
import random
import sys
import time
import pygame

# ============================================================
# SHARED STATE FILE FOR SYNCHRONIZATION
# ============================================================
STATE_FILE = "shared_vehicle_state.json"

# ============================================================
# BAILADILA MINE
# SMART DRIVING ASSISTANCE SYSTEM - V2V VERSION
# ============================================================

pygame.init()

# ============================================================
# WINDOW
# ============================================================

WIDTH = 1280
HEIGHT = 720

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Bailadila Mine - Smart Driving Assistance + V2V")

clock = pygame.time.Clock()
FPS = 60

# ============================================================
# AUDIO INITIALIZATION
# ============================================================

AUDIO_AVAILABLE = True

try:
    pygame.mixer.init(frequency=44100, size=-16, channels=1, buffer=512)
except pygame.error:
    AUDIO_AVAILABLE = False

# ============================================================
# FONTS
# ============================================================

FONT_SMALL = pygame.font.SysFont("arial", 14)
FONT = pygame.font.SysFont("arial", 18)
FONT_BOLD = pygame.font.SysFont("arial", 21, bold=True)
FONT_BIG = pygame.font.SysFont("arial", 28, bold=True)

# ============================================================
# COLORS
# ============================================================

BLACK = (15, 15, 15)
WHITE = (245, 245, 245)

GROUND = (112, 108, 91)
GROUND_DARK = (90, 86, 72)

ROAD = (66, 66, 64)
ROAD_EDGE = (142, 134, 110)
ROAD_LINE = (185, 172, 125)

GREEN = (42, 82, 48)
GREEN_DARK = (29, 59, 35)

ROCK = (78, 72, 64)
ROCK_DARK = (48, 45, 41)

TRUCK_ORANGE = (225, 105, 25)
TRUCK_ORANGE_DARK = (165, 65, 15)

WINDOW_BLUE = (45, 125, 175)
WINDOW_LIGHT = (105, 185, 215)

YELLOW = (245, 205, 45)
HEADLIGHT = (255, 245, 150)

RED = (215, 50, 45)
RED_DARK = (115, 25, 25)

CYAN = (55, 190, 215)
GREY = (170, 170, 170)

V2V_GREEN = (50, 220, 100)
V2V_YELLOW = (245, 190, 40)
V2V_RED = (235, 45, 45)

# ============================================================
# WORLD
# ============================================================

WORLD_WIDTH = 2200
WORLD_HEIGHT = 1500

camera_x = 0.0
camera_y = 0.0

# ============================================================
# BAILADILA DEPOSITS
# ============================================================

deposits = [
    {"name": "DEP-4", "x": 940, "y": 220, "type": "prospective"},
    {"name": "DEP-10", "x": 1110, "y": 350, "type": "operational"},
    {"name": "DEP-11B", "x": 860, "y": 430, "type": "prospective"},
    {"name": "DEP-11", "x": 1080, "y": 500, "type": "operational"},
    {"name": "DEP-5", "x": 760, "y": 590, "type": "operational"},
    {"name": "DEP-14", "x": 1000, "y": 650, "type": "prospective"},
    {"name": "DEP-11C", "x": 1200, "y": 670, "type": "exhausted"},
    {"name": "DEP-14 NMZ", "x": 1090, "y": 820, "type": "operational"},
    {"name": "DEP-13", "x": 770, "y": 960, "type": "exhausted"},
    {"name": "DEP-14 NML", "x": 1030, "y": 1050, "type": "operational"},
]

# ============================================================
# FACILITIES & CONTROL ROOM ORIGIN (0,0)
# ============================================================

facilities = [
    {"name": "CONTROL ROOM", "x": 1500, "y": 300, "w": 200, "h": 100},
    {"name": "BACHELI COMPLEX", "x": 1370, "y": 500, "w": 260, "h": 115},
    {"name": "KIRANDUL COMPLEX", "x": 1380, "y": 880, "w": 275, "h": 115},
    {"name": "CRUSHING PLANT", "x": 1600, "y": 1080, "w": 260, "h": 125},
    {"name": "DISPATCH", "x": 1740, "y": 700, "w": 180, "h": 100},
]

# Set Control Room center point as global relative origin (0, 0)
CONTROL_ROOM = facilities[0]
CR_ORIGIN_X = CONTROL_ROOM["x"] + (CONTROL_ROOM["w"] // 2)
CR_ORIGIN_Y = CONTROL_ROOM["y"] + (CONTROL_ROOM["h"] // 2)


def to_control_room_coords(world_x, world_y):
    """Converts absolute world coordinates to Control Room relative (x, y)."""
    rel_x = round(world_x - CR_ORIGIN_X, 1)
    rel_y = round(world_y - CR_ORIGIN_Y, 1)
    return rel_x, rel_y


# ============================================================
# HAUL ROADS
# ============================================================

roads = [
    [
        (1000, 170),
        (1020, 330),
        (1000, 500),
        (1000, 650),
        (1060, 820),
        (980, 1050),
        (1050, 1280),
    ],
    [(1000, 350), (1120, 360), (1280, 430), (1450, 510)],
    [(1000, 650), (850, 610), (700, 680)],
    [(1000, 650), (1120, 670), (1280, 690)],
    [(1060, 820), (1200, 880), (1400, 940), (1510, 940)],
    [(1050, 1280), (1300, 1200), (1600, 1140)],
    [(1400, 940), (1600, 850), (1820, 750)],
]

# ============================================================
# ROCK OBSTACLES
# ============================================================

random.seed(20)
rocks = []

for i in range(65):
    x = random.randint(550, 1850)
    y = random.randint(150, 1350)

    if 850 < x < 1200 and 200 < y < 1250:
        continue

    radius = random.randint(10, 24)
    rocks.append(pygame.Rect(x - radius, y - radius, radius * 2, radius * 2))


def world_to_screen(x, y):
    return (int(x - camera_x), int(y - camera_y))


def draw_terrain():
    screen.fill(GROUND)
    left_points = []
    right_points = []

    for y in range(100, 1400, 40):
        center = 920 + int(85 * math.sin(y / 170))
        width = 125 + int(35 * math.sin(y / 120))
        left_points.append(world_to_screen(center - width, y))

    for y in range(1400, 100, -40):
        center = 920 + int(85 * math.sin(y / 170))
        width = 125 + int(35 * math.sin(y / 120))
        right_points.append(world_to_screen(center + width, y))

    pygame.draw.polygon(screen, GREEN, left_points + right_points)

    random.seed(100)
    for i in range(40):
        x = random.randint(500, 1500)
        y = random.randint(100, 1400)
        radius = random.randint(12, 38)
        pygame.draw.circle(screen, GREEN_DARK, world_to_screen(x, y), radius)


def draw_roads():
    for road in roads:
        points = [world_to_screen(x, y) for x, y in road]
        if len(points) < 2:
            continue
        pygame.draw.lines(screen, ROAD_EDGE, False, points, 52)
        pygame.draw.lines(screen, ROAD, False, points, 40)
        pygame.draw.lines(screen, ROAD_LINE, False, points, 2)


def get_deposit_color(deposit_type):
    if deposit_type == "operational":
        return RED
    if deposit_type == "exhausted":
        return (60, 115, 165)
    if deposit_type == "prospective":
        return (105, 180, 60)
    return BLACK


def draw_deposits():
    for deposit in deposits:
        sx, sy = world_to_screen(deposit["x"], deposit["y"])
        pygame.draw.circle(screen, (205, 205, 195), (sx, sy), 33)
        pygame.draw.circle(
            screen, get_deposit_color(deposit["type"]), (sx, sy), 15
        )
        text = FONT_BOLD.render(deposit["name"], True, BLACK)
        screen.blit(text, (sx - text.get_width() // 2, sy + 38))


def draw_facilities():
    for facility in facilities:
        rect = pygame.Rect(
            int(facility["x"] - camera_x),
            int(facility["y"] - camera_y),
            facility["w"],
            facility["h"],
        )
        bg_color = (
            (70, 95, 130)
            if facility["name"] == "CONTROL ROOM"
            else (100, 100, 96)
        )
        pygame.draw.rect(screen, bg_color, rect, border_radius=6)
        pygame.draw.rect(screen, (35, 35, 35), rect, 3, border_radius=6)
        text = FONT_BOLD.render(facility["name"], True, WHITE)
        screen.blit(
            text,
            (
                rect.centerx - text.get_width() // 2,
                rect.centery - text.get_height() // 2,
            ),
        )


def draw_rocks():
    for rock in rocks:
        rect = pygame.Rect(
            rock.x - int(camera_x),
            rock.y - int(camera_y),
            rock.width,
            rock.height,
        )
        pygame.draw.ellipse(screen, ROCK, rect)
        pygame.draw.ellipse(screen, ROCK_DARK, rect, 2)


def create_beep(frequency=700, duration=0.12):
    if not AUDIO_AVAILABLE:
        return None
    sample_rate = 44100
    samples = int(sample_rate * duration)
    buffer = array.array("h")
    amplitude = 9000

    for i in range(samples):
        value = int(
            amplitude * math.sin(2 * math.pi * frequency * i / sample_rate)
        )
        buffer.append(value)

    try:
        return pygame.mixer.Sound(buffer=buffer.tobytes())
    except pygame.error:
        return None


warning_beep = create_beep(650, 0.12)
critical_beep = create_beep(1000, 0.18)


class Truck:

    def __init__(self, x=1000, y=300, angle=0):
        self.x = x
        self.y = y
        self.angle = angle
        self.speed = 0
        self.max_speed = 5.5
        self.reverse_speed = 2.5
        self.acceleration = 0.13
        self.brake = 0.20
        self.width = 48
        self.length = 92
        self.distance = 0

    def update(self, keys):
        old_x = self.x
        old_y = self.y

        if keys[pygame.K_w] or keys[pygame.K_UP]:
            self.speed += self.acceleration
        elif keys[pygame.K_s] or keys[pygame.K_DOWN]:
            self.speed -= self.brake
        else:
            if self.speed > 0:
                self.speed -= 0.045
            elif self.speed < 0:
                self.speed += 0.045

        if abs(self.speed) < 0.03:
            self.speed = 0

        self.speed = max(-self.reverse_speed, min(self.speed, self.max_speed))

        steering = 0
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            steering = -1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            steering = 1

        if steering != 0 and abs(self.speed) > 0.15:
            steering_power = 2.2 * abs(self.speed) / self.max_speed
            if self.speed < 0:
                steering_power *= -1
            self.angle += steering * steering_power

        radians = math.radians(self.angle)
        self.x += math.sin(radians) * self.speed
        self.y -= math.cos(radians) * self.speed

        dx = self.x - old_x
        dy = self.y - old_y
        self.distance += math.sqrt(dx * dx + dy * dy)

        self.x = max(80, min(WORLD_WIDTH - 80, self.x))
        self.y = max(80, min(WORLD_HEIGHT - 80, self.y))

    def get_collision_rect(self):
        rect = pygame.Rect(0, 0, self.length - 12, self.width)
        rect.center = (int(self.x), int(self.y))
        return rect

    def draw(self, body_color=TRUCK_ORANGE, outline_color=BLACK):
        truck_w = 48
        truck_h = 96
        truck_surface = pygame.Surface((truck_w, truck_h), pygame.SRCALPHA)

        pygame.draw.ellipse(truck_surface, (25, 25, 25, 90), (4, 8, 40, 84))

        dark_body = (
            max(0, body_color[0] - 60),
            max(0, body_color[1] - 40),
            max(0, body_color[2] - 30),
        )

        dump_body = [(5, 8), (35, 8), (42, 48), (39, 58), (9, 58), (6, 48)]
        pygame.draw.polygon(truck_surface, dark_body, dump_body)
        pygame.draw.polygon(
            truck_surface,
            body_color,
            [(7, 7), (33, 7), (39, 46), (36, 54), (10, 54), (8, 46)],
        )

        pygame.draw.line(truck_surface, YELLOW, (7, 8), (33, 8), 3)
        pygame.draw.line(truck_surface, dark_body, (10, 20), (36, 20), 2)
        pygame.draw.line(truck_surface, dark_body, (9, 33), (38, 33), 2)
        pygame.draw.line(truck_surface, dark_body, (9, 46), (38, 46), 2)

        pygame.draw.rect(truck_surface, BLACK, (7, 54, 34, 8), border_radius=2)

        cabin = [(9, 57), (37, 57), (40, 82), (7, 82)]
        pygame.draw.polygon(truck_surface, dark_body, cabin)
        pygame.draw.polygon(
            truck_surface,
            body_color,
            [(11, 58), (35, 58), (38, 80), (9, 80)],
        )

        windshield = [(13, 60), (33, 60), (35, 70), (11, 70)]
        pygame.draw.polygon(truck_surface, WINDOW_BLUE, windshield)
        pygame.draw.line(truck_surface, WINDOW_LIGHT, (15, 61), (12, 69), 2)
        pygame.draw.line(truck_surface, BLACK, (23, 60), (23, 70), 2)

        pygame.draw.rect(truck_surface, WINDOW_BLUE, (10, 72, 10, 7))
        pygame.draw.rect(truck_surface, WINDOW_BLUE, (27, 72, 9, 7))

        pygame.draw.rect(truck_surface, BLACK, (10, 81, 28, 7), border_radius=2)
        for gx in range(14, 37, 5):
            pygame.draw.line(truck_surface, GREY, (gx, 82), (gx, 87), 1)

        pygame.draw.circle(truck_surface, HEADLIGHT, (13, 83), 3)
        pygame.draw.circle(truck_surface, HEADLIGHT, (35, 83), 3)

        pygame.draw.rect(truck_surface, YELLOW, (7, 88, 34, 5), border_radius=2)

        for wx, wy in [(5, 25), (43, 25), (5, 67), (43, 67)]:
            pygame.draw.circle(truck_surface, BLACK, (wx, wy), 7)
            pygame.draw.circle(truck_surface, (55, 55, 55), (wx, wy), 4)
            pygame.draw.circle(truck_surface, GREY, (wx, wy), 2)

        pygame.draw.rect(truck_surface, outline_color, (8, 56, 32, 34), 2)

        rotated = pygame.transform.rotate(truck_surface, -self.angle)
        rect = rotated.get_rect(center=world_to_screen(self.x, self.y))
        screen.blit(rotated, rect)


class AITruck:

    def __init__(self, truck_id, path, speed=2.0, reverse=False):
        self.truck_id = truck_id
        self.path = path
        self.path_index = 0
        self.speed = speed
        self.x, self.y = path[0]
        self.angle = 0
        self.reverse = reverse
        self.active = True
        self.is_auto_braking = False

    def update(self):
        if not self.active or self.is_auto_braking:
            return

        if self.path_index >= len(self.path) - 1:
            self.path_index = 0
            self.x, self.y = self.path[0]

        target_x, target_y = self.path[self.path_index + 1]
        dx = target_x - self.x
        dy = target_y - self.y
        distance = math.sqrt(dx * dx + dy * dy)

        if distance < 10:
            self.path_index += 1
            return

        self.angle = math.degrees(math.atan2(dx, -dy))
        self.x += dx / distance * self.speed
        self.y += dy / distance * self.speed

    def get_collision_rect(self):
        rect = pygame.Rect(0, 0, 80, 40)
        rect.center = (int(self.x), int(self.y))
        return rect

    def draw(self):
        truck_w = 42
        truck_h = 82
        surf = pygame.Surface((truck_w, truck_h), pygame.SRCALPHA)

        pygame.draw.ellipse(surf, (20, 20, 20, 80), (3, 7, 36, 72))
        pygame.draw.polygon(
            surf,
            (155, 55, 25),
            [(5, 8), (31, 8), (37, 42), (34, 50), (8, 50), (5, 42)],
        )
        pygame.draw.polygon(
            surf,
            (205, 75, 25),
            [(7, 7), (29, 7), (34, 40), (32, 47), (10, 47), (8, 40)],
        )
        pygame.draw.polygon(
            surf,
            (190, 70, 20),
            [(8, 50), (34, 50), (36, 70), (6, 70)],
        )
        pygame.draw.polygon(
            surf,
            WINDOW_BLUE,
            [(11, 53), (31, 53), (33, 62), (9, 62)],
        )
        pygame.draw.rect(surf, BLACK, (8, 70, 26, 7))

        for wx, wy in [(4, 25), (38, 25), (4, 61), (38, 61)]:
            pygame.draw.circle(surf, BLACK, (wx, wy), 6)
            pygame.draw.circle(surf, GREY, (wx, wy), 2)

        rotated = pygame.transform.rotate(surf, -self.angle)
        rect = rotated.get_rect(center=world_to_screen(self.x, self.y))
        screen.blit(rotated, rect)


player = Truck()

ai_trucks = [
    AITruck(
        "TRUCK-02",
        [
            (1000, 650),
            (1120, 670),
            (1280, 690),
            (1450, 510),
            (1280, 430),
            (1120, 360),
            (1000, 350),
            (1000, 650),
        ],
        speed=1.7,
    ),
    AITruck(
        "TRUCK-03",
        [
            (1050, 1280),
            (1300, 1200),
            (1600, 1140),
            (1510, 940),
            (1400, 940),
            (1200, 880),
            (1060, 820),
            (1050, 1280),
        ],
        speed=1.4,
    ),
    AITruck(
        "TRUCK-04",
        [
            (1000, 170),
            (1020, 330),
            (1000, 500),
            (1000, 650),
            (1060, 820),
            (980, 1050),
            (1050, 1280),
        ],
        speed=1.1,
    ),
]

V2V_SAFE_DISTANCE = 180
V2V_WARNING_DISTANCE = 120
V2V_CRITICAL_DISTANCE = 70

v2v_status = "SAFE"
nearest_truck = None
nearest_distance = 99999
last_beep_time = 0
fog_density = 100


def detect_v2v():
    global v2v_status, nearest_truck, nearest_distance

    nearest_truck = None
    nearest_distance = 99999

    for other in ai_trucks:
        if not other.active:
            continue
        dx = other.x - player.x
        dy = other.y - player.y
        distance = math.sqrt(dx * dx + dy * dy)

        if distance < nearest_distance:
            nearest_distance = distance
            nearest_truck = other

    if nearest_distance <= V2V_CRITICAL_DISTANCE:
        v2v_status = "CRITICAL"
    elif nearest_distance <= V2V_WARNING_DISTANCE:
        v2v_status = "WARNING"
    else:
        v2v_status = "SAFE"


def apply_v2v_auto_braking():
    if nearest_distance <= V2V_CRITICAL_DISTANCE:
        if player.speed > 0:
            player.speed = max(0.0, player.speed - player.brake * 2.0)
        elif player.speed < 0:
            player.speed = min(0.0, player.speed + player.brake * 2.0)
    elif nearest_distance <= V2V_WARNING_DISTANCE:
        if player.speed > 2.5:
            player.speed -= player.brake * 0.5

    for i, truck1 in enumerate(ai_trucks):
        dx_p = player.x - truck1.x
        dy_p = player.y - truck1.y
        dist_p = math.sqrt(dx_p * dx_p + dy_p * dy_p)

        truck1_stop = dist_p <= V2V_CRITICAL_DISTANCE

        for j, truck2 in enumerate(ai_trucks):
            if i != j and truck2.active:
                dx_t = truck2.x - truck1.x
                dy_t = truck2.y - truck1.y
                dist_t = math.sqrt(dx_t * dx_t + dy_t * dy_t)
                if dist_t <= V2V_CRITICAL_DISTANCE:
                    truck1_stop = True
                    break

        truck1.is_auto_braking = truck1_stop


def play_v2v_alert():
    global last_beep_time
    current_time = pygame.time.get_ticks()
    if current_time - last_beep_time < 650:
        return
    last_beep_time = current_time

    if not AUDIO_AVAILABLE:
        return

    if v2v_status == "CRITICAL" and critical_beep:
        critical_beep.play()
    elif v2v_status == "WARNING" and warning_beep:
        warning_beep.play()


def draw_v2v_alert():
    if nearest_truck is None or nearest_distance > V2V_SAFE_DISTANCE:
        return

    player_pos = world_to_screen(player.x, player.y)
    other_pos = world_to_screen(nearest_truck.x, nearest_truck.y)
    line_color = V2V_RED if v2v_status == "CRITICAL" else V2V_YELLOW

    pygame.draw.line(screen, line_color, player_pos, other_pos, 4)

    radius = int(max(12, 32 - nearest_distance / 8))
    pygame.draw.circle(screen, line_color, other_pos, radius, 3)

    label = FONT_BOLD.render(
        f"{nearest_truck.truck_id}  {int(nearest_distance)} m", True, WHITE
    )
    label_rect = label.get_rect(center=(other_pos[0], other_pos[1] - 40))

    pygame.draw.rect(screen, BLACK, label_rect.inflate(12, 8), border_radius=5)
    screen.blit(label, label_rect)

    if v2v_status == "CRITICAL":
        panel = pygame.Rect(WIDTH // 2 - 300, HEIGHT - 175, 600, 70)
        pygame.draw.rect(screen, RED_DARK, panel, border_radius=10)
        pygame.draw.rect(screen, V2V_RED, panel, 3, border_radius=10)
        text = FONT_BIG.render(
            "V2V AUTO-BRAKE ACTIVE - VEHICLE IN REACH", True, WHITE
        )
    else:
        panel = pygame.Rect(WIDTH // 2 - 270, HEIGHT - 165, 540, 60)
        pygame.draw.rect(screen, (115, 85, 20), panel, border_radius=10)
        pygame.draw.rect(screen, V2V_YELLOW, panel, 3, border_radius=10)
        text = FONT_BOLD.render(
            "V2V WARNING - VEHICLE APPROACHING", True, WHITE
        )

    screen.blit(
        text,
        (
            panel.centerx - text.get_width() // 2,
            panel.centery - text.get_height() // 2,
        ),
    )


def check_vehicle_collision():
    player_rect = player.get_collision_rect()
    for other in ai_trucks:
        if player_rect.colliderect(other.get_collision_rect()):
            return True
    return False


def check_environment_collision():
    truck_rect = player.get_collision_rect()
    for rock in rocks:
        if truck_rect.colliderect(rock):
            return True, "ROCK / OBSTACLE"

    for facility in facilities:
        facility_rect = pygame.Rect(
            facility["x"], facility["y"], facility["w"], facility["h"]
        )
        if truck_rect.colliderect(facility_rect):
            return True, f"{facility['name']}"

    return False, ""


def update_camera():
    global camera_x, camera_y
    target_x = player.x - WIDTH / 2
    target_y = player.y - HEIGHT / 2

    camera_x += (target_x - camera_x) * 0.08
    camera_y += (target_y - camera_y) * 0.08

    camera_x = max(0, min(WORLD_WIDTH - WIDTH, camera_x))
    camera_y = max(0, min(WORLD_HEIGHT - HEIGHT, camera_y))


def draw_fog():
    fog = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    fog.fill((210, 210, 210, fog_density))

    clear = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    center = (WIDTH // 2, HEIGHT // 2)

    pygame.draw.circle(clear, (0, 0, 0, 255), center, 220)
    pygame.draw.circle(clear, (0, 0, 0, 100), center, 280)

    fog.blit(clear, (0, 0), special_flags=pygame.BLEND_RGBA_SUB)
    screen.blit(fog, (0, 0))


def draw_hud():
    panel = pygame.Surface((WIDTH, 85), pygame.SRCALPHA)
    panel.fill((15, 15, 15, 230))
    screen.blit(panel, (0, 0))

    title = FONT_BOLD.render(
        "BAILADILA MINE - SMART DRIVING ASSISTANCE", True, WHITE
    )
    screen.blit(title, (20, 8))

    speed_kmh = abs(player.speed) * 8
    speed_text = FONT.render(f"Speed : {speed_kmh:05.1f} km/h", True, WHITE)
    screen.blit(speed_text, (20, 47))

    heading = int(player.angle) % 360
    heading_text = FONT.render(f"Heading : {heading:03d}°", True, WHITE)
    screen.blit(heading_text, (200, 47))

    # Display position relative to Control Room Origin (0,0)
    p_rel_x, p_rel_y = to_control_room_coords(player.x, player.y)
    pos_text = FONT.render(
        f"Pos (CR Origin): ({p_rel_x:+.0f}, {p_rel_y:+.0f})", True, WHITE
    )
    screen.blit(pos_text, (350, 47))

    v2v_color = (
        V2V_GREEN
        if v2v_status == "SAFE"
        else V2V_YELLOW if v2v_status == "WARNING" else V2V_RED
    )
    v2v_text = FONT_BOLD.render(f"V2V : {v2v_status}", True, v2v_color)
    screen.blit(v2v_text, (600, 45))

    if nearest_truck:
        vehicle_text = FONT.render(
            f"Nearest : {nearest_truck.truck_id} ({int(nearest_distance)} m)",
            True,
            WHITE,
        )
    else:
        vehicle_text = FONT.render("Nearest : NONE", True, WHITE)

    screen.blit(vehicle_text, (730, 47))

    visibility = max(20, 100 - int(fog_density * 0.45))
    fog_text = FONT.render(f"Visibility : {visibility}%", True, WHITE)
    screen.blit(fog_text, (970, 47))

    distance_text = FONT.render(
        f"Trip : {player.distance / 10:.1f} m", True, WHITE
    )
    screen.blit(distance_text, (1130, 47))


def draw_minimap():
    map_w = 220
    map_h = 150
    x0 = WIDTH - map_w - 20
    y0 = 100

    pygame.draw.rect(screen, (25, 25, 25), (x0, y0, map_w, map_h))
    pygame.draw.rect(screen, WHITE, (x0, y0, map_w, map_h), 2)

    for road in roads:
        points = [
            (
                int(x0 + x / WORLD_WIDTH * map_w),
                int(y0 + y / WORLD_HEIGHT * map_h),
            )
            for x, y in road
        ]
        if len(points) > 1:
            pygame.draw.lines(screen, ROAD_EDGE, False, points, 3)

    for deposit in deposits:
        px = x0 + deposit["x"] / WORLD_WIDTH * map_w
        py = y0 + deposit["y"] / WORLD_HEIGHT * map_h
        pygame.draw.circle(
            screen, get_deposit_color(deposit["type"]), (int(px), int(py)), 4
        )

    for other in ai_trucks:
        px = x0 + other.x / WORLD_WIDTH * map_w
        py = y0 + other.y / WORLD_HEIGHT * map_h
        color = (
            V2V_RED
            if nearest_truck == other
            and nearest_distance <= V2V_WARNING_DISTANCE
            else CYAN
        )
        pygame.draw.circle(screen, color, (int(px), int(py)), 4)

    px = x0 + player.x / WORLD_WIDTH * map_w
    py = y0 + player.y / WORLD_HEIGHT * map_h
    pygame.draw.circle(screen, YELLOW, (int(px), int(py)), 5)

    label = FONT_SMALL.render("V2V MINIMAP", True, WHITE)
    screen.blit(label, (x0 + 7, y0 + 5))


def draw_legend():
    x = 20
    y = HEIGHT - 105
    panel = pygame.Rect(x, y, 340, 85)

    pygame.draw.rect(screen, (20, 20, 20), panel, border_radius=5)
    pygame.draw.rect(screen, WHITE, panel, 2, border_radius=5)

    controls = [
        "W / ↑ : Accelerate",
        "S / ↓ : Brake / Reverse",
        "A / ← : Steer Left",
        "D / → : Steer Right",
        "P : Pause   R : Reset   ESC : Exit",
    ]

    for i, line in enumerate(controls):
        text = FONT_SMALL.render(line, True, WHITE)
        screen.blit(text, (x + 10, y + 5 + i * 16))


def draw_v2v_status_panel():
    x = WIDTH - 245
    y = HEIGHT - 125
    panel = pygame.Rect(x, y, 225, 105)

    pygame.draw.rect(screen, (20, 20, 20), panel, border_radius=8)
    pygame.draw.rect(
        screen,
        V2V_GREEN
        if v2v_status == "SAFE"
        else V2V_YELLOW if v2v_status == "WARNING" else V2V_RED,
        panel,
        3,
        border_radius=8,
    )

    title = FONT_BOLD.render("V2V MONITOR", True, WHITE)
    screen.blit(title, (x + 12, y + 8))

    status = FONT.render(
        f"Status : {v2v_status}",
        True,
        V2V_GREEN
        if v2v_status == "SAFE"
        else V2V_YELLOW if v2v_status == "WARNING" else V2V_RED,
    )
    screen.blit(status, (x + 12, y + 35))

    if nearest_truck:
        text = FONT_SMALL.render(f"{nearest_truck.truck_id}", True, WHITE)
        distance = FONT_SMALL.render(
            f"Distance : {int(nearest_distance)} m", True, WHITE
        )
        screen.blit(text, (x + 12, y + 58))
        screen.blit(distance, (x + 12, y + 78))


dashboard_mode = False
HAZARD_ZONE = pygame.Rect(1180, 620, 260, 220)


def get_fleet_data():
    p_rel_x, p_rel_y = to_control_room_coords(player.x, player.y)
    fleet = [
        {
            "id": "TRUCK-01",
            "world_x": int(player.x),
            "world_y": int(player.y),
            "x": int(p_rel_x),
            "y": int(p_rel_y),
            "speed": round(abs(player.speed) * 8, 1),
            "network": "ONLINE",
            "risk": v2v_status,
        }
    ]

    for other in ai_trucks:
        risk = "SAFE"
        if nearest_truck is other and v2v_status in ("WARNING", "CRITICAL"):
            risk = v2v_status
        o_rel_x, o_rel_y = to_control_room_coords(other.x, other.y)
        fleet.append(
            {
                "id": other.truck_id,
                "world_x": int(other.x),
                "world_y": int(other.y),
                "x": int(o_rel_x),
                "y": int(o_rel_y),
                "speed": round(abs(other.speed) * 8, 1),
                "network": "ONLINE" if other.active else "OFFLINE",
                "risk": risk,
            }
        )
    return fleet


def risk_color(risk):
    if risk == "CRITICAL":
        return V2V_RED
    if risk == "WARNING":
        return V2V_YELLOW
    return V2V_GREEN


def is_in_hazard(x, y):
    return HAZARD_ZONE.collidepoint(int(x), int(y))


def draw_control_map():
    map_x, map_y, map_w, map_h = 25, 90, 720, 545
    pygame.draw.rect(screen, (50, 62, 53), (map_x, map_y, map_w, map_h))
    pygame.draw.rect(screen, WHITE, (map_x, map_y, map_w, map_h), 2)

    for gx in range(map_x, map_x + map_w, 50):
        pygame.draw.line(screen, (75, 88, 78), (gx, map_y), (gx, map_y + map_h))
    for gy in range(map_y, map_y + map_h, 50):
        pygame.draw.line(screen, (75, 88, 78), (map_x, gy), (map_x + map_w, gy))

    for road in roads:
        points = [
            (
                int(map_x + x / WORLD_WIDTH * map_w),
                int(map_y + y / WORLD_HEIGHT * map_h),
            )
            for x, y in road
        ]
        if len(points) > 1:
            pygame.draw.lines(screen, ROAD_EDGE, False, points, 8)
            pygame.draw.lines(screen, ROAD, False, points, 5)

    hz = pygame.Rect(
        int(map_x + HAZARD_ZONE.x / WORLD_WIDTH * map_w),
        int(map_y + HAZARD_ZONE.y / WORLD_HEIGHT * map_h),
        max(10, int(HAZARD_ZONE.width / WORLD_WIDTH * map_w)),
        max(10, int(HAZARD_ZONE.height / WORLD_HEIGHT * map_h)),
    )
    pygame.draw.rect(screen, RED_DARK, hz)
    pygame.draw.rect(screen, RED, hz, 2)
    label = FONT_SMALL.render("GEOFENCE HAZARD", True, WHITE)
    screen.blit(
        label,
        (
            hz.centerx - label.get_width() // 2,
            hz.centery - label.get_height() // 2,
        ),
    )

    # Highlight Control Room Facility Origin (0,0) on 2D Twin map
    cr_map_x = int(map_x + CR_ORIGIN_X / WORLD_WIDTH * map_w)
    cr_map_y = int(map_y + CR_ORIGIN_Y / WORLD_HEIGHT * map_h)
    pygame.draw.circle(screen, CYAN, (cr_map_x, cr_map_y), 6)
    cr_lbl = FONT_SMALL.render("ORIGIN (0,0)", True, CYAN)
    screen.blit(cr_lbl, (cr_map_x + 8, cr_map_y - 10))

    for vehicle in get_fleet_data():
        vx = int(map_x + vehicle["world_x"] / WORLD_WIDTH * map_w)
        vy = int(map_y + vehicle["world_y"] / WORLD_HEIGHT * map_h)
        in_hazard = is_in_hazard(vehicle["world_x"], vehicle["world_y"])
        color = (
            RED
            if in_hazard
            else (YELLOW if vehicle["id"] == "TRUCK-01" else CYAN)
        )
        pygame.draw.circle(screen, color, (vx, vy), 9)
        pygame.draw.circle(screen, WHITE, (vx, vy), 9, 2)
        name = FONT_SMALL.render(vehicle["id"], True, WHITE)
        screen.blit(name, (vx - name.get_width() // 2, vy - 25))

    caption = FONT_BOLD.render("2D DIGITAL TWIN - BAILADILA MINE", True, WHITE)
    screen.blit(caption, (map_x + 12, map_y + 10))


def draw_telemetry_panel():
    px, py, pw, ph = 765, 90, 490, 545
    pygame.draw.rect(screen, (24, 28, 36), (px, py, pw, ph), border_radius=8)
    pygame.draw.rect(screen, GREY, (px, py, pw, ph), 2, border_radius=8)

    title = FONT_BIG.render("LIVE TELEMETRY (x,y @ CR 0,0)", True, WHITE)
    screen.blit(title, (px + pw // 2 - title.get_width() // 2, py + 18))

    headers = ["ID", "X_rel", "Y_rel", "SPD", "NET", "RISK"]
    cols = [px + 14, px + 105, px + 165, px + 225, px + 305, px + 390]
    hy = py + 72
    for i, h in enumerate(headers):
        screen.blit(FONT_SMALL.render(h, True, YELLOW), (cols[i], hy))
    pygame.draw.line(
        screen, GREY, (px + 10, hy + 25), (px + pw - 10, hy + 25), 1
    )

    fleet = get_fleet_data()
    row_y = hy + 38
    for v in fleet:
        values = [
            v["id"],
            str(v["x"]),
            str(v["y"]),
            str(v["speed"]),
            v["network"],
            v["risk"],
        ]
        for i, value in enumerate(values):
            color = WHITE
            if value == "ONLINE":
                color = V2V_GREEN
            elif value == "OFFLINE":
                color = V2V_RED
            elif value in ("SAFE", "WARNING", "CRITICAL"):
                color = risk_color(value)
            screen.blit(FONT_SMALL.render(value, True, color), (cols[i], row_y))
        row_y += 42

    total = len(fleet)
    active = sum(v["network"] == "ONLINE" for v in fleet)
    hazard_count = sum(
        is_in_hazard(v["world_x"], v["world_y"]) for v in fleet
    )
    alerts = sum(v["risk"] in ("WARNING", "CRITICAL") for v in fleet)
    sy = py + 280
    pygame.draw.line(screen, GREY, (px + 15, sy), (px + pw - 15, sy), 2)
    sy += 20
    summary = [
        f"TOTAL VEHICLES : {total}",
        f"ACTIVE VEHICLES : {active}",
        f"OFFLINE : {total - active}",
        f"V2V ALERTS : {alerts}",
        f"GEOFENCE ALERTS : {hazard_count}",
        f"ORIGIN REF : CONTROL ROOM ({CR_ORIGIN_X}, {CR_ORIGIN_Y})",
    ]
    for item in summary:
        screen.blit(FONT.render(item, True, WHITE), (px + 28, sy))
        sy += 38


def draw_control_room():
    screen.fill((12, 16, 22))
    title = FONT_BIG.render(
        "SMART MINING FLEET - CENTRAL CONTROL ROOM", True, WHITE
    )
    screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 28))

    draw_control_map()
    draw_telemetry_panel()

    pygame.draw.rect(screen, (22, 26, 32), (0, 655, WIDTH, 65))
    fleet = get_fleet_data()
    hazard_present = any(
        is_in_hazard(v["world_x"], v["world_y"]) for v in fleet
    )
    if v2v_status == "CRITICAL" or hazard_present:
        status, color = "SYSTEM STATUS: ALERT", V2V_RED
    elif v2v_status == "WARNING":
        status, color = "SYSTEM STATUS: WARNING", V2V_YELLOW
    else:
        status, color = "SYSTEM STATUS: ONLINE", V2V_GREEN
    screen.blit(FONT_BOLD.render(status, True, color), (25, 678))
    hint = FONT_SMALL.render(
        "TAB: Simulation / Control Room   P: Pause   R: Reset   ESC: Exit",
        True,
        GREY,
    )
    screen.blit(hint, (720, 680))


# ============================================================
# EXPORT REAL-TIME STATE TO HUD DISPLAY
# ============================================================


def export_vehicle_state(keys):
    speed_kmh = abs(player.speed) * 8.0
    speed_ms = speed_kmh / 3.6

    stopping_dist = (speed_ms**2) / (2 * 4.0) + 5.0 if speed_ms > 0 else 0.0
    req_gap = float(V2V_CRITICAL_DISTANCE)  # same threshold that triggers CRITICAL

    dist = nearest_distance if nearest_distance < 9999 else 999.0
    margin = dist - req_gap

    action = "CONTINUE"
    if v2v_status == "WARNING":
        action = "SLOW DOWN"
    elif v2v_status == "CRITICAL":
        action = "EMERGENCY BRAKE"

    # Convert coordinates relative to Control Room Origin (0,0)
    p_rel_x, p_rel_y = to_control_room_coords(player.x, player.y)

    other_list = []
    for other in ai_trucks:
        o_rel_x, o_rel_y = to_control_room_coords(other.x, other.y)
        other_list.append(
            {
                "id": other.truck_id,
                "speed_kmh": round(abs(other.speed) * 8.0, 1),
                "x": o_rel_x,
                "y": o_rel_y,
            }
        )

    visibility_idx = max(20, 100 - int(fog_density * 0.45))

    if nearest_truck:
        e_rel_x, e_rel_y = to_control_room_coords(
            nearest_truck.x, nearest_truck.y
        )
    else:
        e_rel_x, e_rel_y = 0.0, 0.0

    state_data = {
        "timestamp": time.time(),
        "origin": {
            "facility": "CONTROL ROOM",
            "world_origin_x": CR_ORIGIN_X,
            "world_origin_y": CR_ORIGIN_Y,
        },
        "haul_vehicle": {
            "id": "HAUL-101",
            "speed_kmh": round(speed_kmh, 1),
            "x": p_rel_x,
            "y": p_rel_y,
        },
        "excavator": {
            "id": nearest_truck.truck_id if nearest_truck else "NONE",
            "x": e_rel_x,
            "y": e_rel_y,
        },
        "distance_m": round(dist, 1),
        "visibility_index": visibility_idx,
        "safety": {
            "status": v2v_status,
            "action": action,
            "ttc_s": (
                round(dist / max(speed_ms, 0.1), 1) if speed_ms > 0 else 99.9
            ),
            "stopping_distance_m": round(stopping_dist, 1),
            "required_gap_m": round(req_gap, 1),
            "safety_margin_m": round(margin, 1),
        },
        "other_vehicles": other_list,
        "control": {
            "throttle": round(player.speed / player.max_speed, 2),
            "brake": bool(
                keys[pygame.K_s]
                or keys[pygame.K_DOWN]
                or v2v_status == "CRITICAL"
            ),
        },
        "sensor_source": "V2V CONTROL LINK",
    }

    try:
        tmp_file = STATE_FILE + ".tmp"
        with open(tmp_file, "w", encoding="utf-8") as f:
            json.dump(state_data, f)
        os.replace(tmp_file, STATE_FILE)
    except Exception:
        pass


# ============================================================
# PAUSE & RESET
# ============================================================

paused = False


def draw_pause():
    if not paused:
        return
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 150))
    screen.blit(overlay, (0, 0))
    text = FONT_BIG.render("SIMULATION PAUSED", True, WHITE)
    screen.blit(text, (WIDTH // 2 - text.get_width() // 2, HEIGHT // 2))


def reset_simulation():
    global camera_x, camera_y
    player.x = 1000
    player.y = 300
    player.angle = 0
    player.speed = 0
    player.distance = 0
    camera_x = 0
    camera_y = 0

    for truck in ai_trucks:
        truck.path_index = 0
        truck.x, truck.y = truck.path[0]


# ============================================================
# MAIN LOOP
# ============================================================

running = True
environment_collision = False
collision_reason = ""

while running:
    clock.tick(FPS)

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                running = False
            elif event.key == pygame.K_TAB:
                dashboard_mode = not dashboard_mode
            elif event.key == pygame.K_p:
                paused = not paused
            elif event.key == pygame.K_r:
                reset_simulation()
                environment_collision = False
                collision_reason = ""

    keys = pygame.key.get_pressed()

    if not paused:
        player.update(keys)

        detect_v2v()
        apply_v2v_auto_braking()

        for other in ai_trucks:
            other.update()

        if v2v_status in ("WARNING", "CRITICAL"):
            play_v2v_alert()

        environment_collision, collision_reason = (
            check_environment_collision()
        )
        if environment_collision:
            player.speed = 0

        if check_vehicle_collision():
            player.speed = 0
            v2v_status = "CRITICAL"

        update_camera()

    export_vehicle_state(keys)

    if dashboard_mode:
        draw_control_room()
    else:
        draw_terrain()
        draw_roads()
        draw_deposits()
        draw_facilities()
        draw_rocks()

        for other in ai_trucks:
            other.draw()

        player.draw()
        draw_v2v_alert()
        draw_fog()
        draw_hud()
        draw_minimap()
        draw_v2v_status_panel()
        draw_legend()

        if environment_collision:
            panel = pygame.Rect(WIDTH // 2 - 270, 105, 540, 70)
            pygame.draw.rect(screen, RED_DARK, panel, border_radius=8)
            pygame.draw.rect(screen, RED, panel, 3, border_radius=8)
            text = FONT_BIG.render(
                f"COLLISION : {collision_reason}", True, WHITE
            )
            screen.blit(
                text,
                (
                    panel.centerx - text.get_width() // 2,
                    panel.centery - text.get_height() // 2,
                ),
            )

        draw_pause()

    pygame.display.flip()

pygame.quit()
sys.exit()