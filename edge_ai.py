"""
SIH 26007 - Explainable Edge Safety Decision Engine
Physics + visibility + hazard distance. No claim of trained AI.
"""
import math

def calculate_stopping_distance(speed_kmh, reaction_time=1.0, deceleration=4.5):
    speed_ms = max(0.0, float(speed_kmh)) / 3.6
    reaction_dist = speed_ms * reaction_time
    braking_dist = (speed_ms ** 2) / (2 * deceleration)
    return reaction_dist + braking_dist

def calculate_ttc(distance_m, speed_kmh):
    speed_ms = max(0.1, float(speed_kmh)) / 3.6
    return max(0.0, float(distance_m) / speed_ms)

def assess_safety(telemetry):
    speed = float(telemetry.get("speed", 0.0))
    distance = max(0.0, float(telemetry.get("distance", 999.0)))
    fog_level = int(telemetry.get("fog_level", 1))
    visibility = float(telemetry.get("visibility_index", max(10, 100 - 18*(fog_level-1))))

    stopping = calculate_stopping_distance(speed)
    # Poor visibility increases the required separation margin.
    visibility_factor = 1.0 + (max(0.0, 100.0 - visibility) / 100.0) * 0.8
    required = max(0.6, stopping * visibility_factor)
    warning = required * 1.75
    ttc = calculate_ttc(distance, speed)

    if distance <= required or ttc < 0.08:
        status = "CRITICAL"
        action = "EMERGENCY BRAKING REQUIRED"
    elif distance <= warning or ttc < 3.5:
        status = "WARNING"
        action = "REDUCE SPEED / INCREASE GAP"
    else:
        status = "SAFE"
        action = "SAFE TO PROCEED"

    margin = distance - required
    confidence = max(0.0, min(100.0, 60.0 + min(25.0, abs(margin) * 2.0)
                              + min(15.0, max(0.0, 5.0 - ttc) * 3.0)))

    reasons = []
    if distance <= required:
        reasons.append("hazard inside stopping envelope")
    if ttc < 3.5:
        reasons.append(f"TTC {ttc:.1f}s")
    if visibility < 70:
        reasons.append(f"visibility {visibility:.0f}%")
    if not reasons:
        reasons.append("adequate separation and visibility")

    return {
        "status": status,
        "action": action,
        "ttc": round(ttc, 2),
        "stopping_distance": round(stopping, 2),
        "required_gap": round(required, 2),
        "safety_margin": round(margin, 2),
        "visibility_index": round(visibility, 1),
        "confidence": round(confidence, 1),
        "reason": " | ".join(reasons),
    }

def predict_vehicle_risk(telemetry):
    # Backward-compatible API used by the original dashboards.
    return assess_safety(telemetry)["status"]
