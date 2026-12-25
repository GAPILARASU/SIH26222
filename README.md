# Smart Safety and V2V/V2I Coordination System for Urban Logistics Fleets

**Smart India Hackathon 2026** | PS 26222 (Student Innovation) | Transportation & Logistics | Hardware
**Team:** Lightning Warriors (ID 150514)

## Problem
Fog, smog, rain and poor lighting make hazards hard to see. Delivery vehicles risk collisions or slow down, which delays traffic and deliveries.

## Status
This is a scale prototype that warns the driver and brakes. It was first built for mine safety (PS 26007) and is being adapted to urban logistics, so some file and screen names still refer to mining.

## Prototype vs intended hardware
| Used in prototype | Stands in for |
|---|---|
| Laptop | Raspberry Pi or Jetson |
| Ultrasonic sensor | Radar + LiDAR |
| Servo | Vehicle brake actuator |
| Toy truck | Real vehicle |

## How it works
1. The ESP32 reads the distance and sends it over Wi-Fi.
2. The laptop estimates closing speed and picks SAFE, WARNING or CRITICAL using fixed rules.
3. The ESP32 drives the LEDs, buzzer and brake servo (partial at warning, full when critical).
4. MATLAB dehazes video for the driver display.
5. The fleet and V2V view is simulated in Python.

## Run
Needs Python 3, MATLAB, and Arduino IDE with the ArduinoJson and ESP32Servo libraries.
1. Set your Wi-Fi details in `esp32_firmware/esp32_firmware.ino` and upload it.
2. Set the ESP32 IP address in `esp32_link.py`.
3. Run `run_all.bat`.

For recorded video, run `video_dehazing.m` (close the live camera script first).

## Limitations
- Live camera dehazing has high latency.
- The ultrasonic sensor has a short range, and no echo is treated as clear.
- The brake decision depends on Wi-Fi. The ESP32 brakes on its own only if the connection drops.
- The light sensor reading is not used yet.

## Proposed design (not built yet)
- Onboard computer (Raspberry Pi or Jetson) for processing and braking decisions.
- Radar and LiDAR, weighted toward radar when fog weakens optical sensing.
- Camera-based detection of vehicles, pedestrians and riders.
- Real V2V/V2I communication and a control room view.
- Driver display, sound and vibration alerts.

## Testing still needed
Stopping distance, warning time, detection range, latency and false alarms.

## References
- He, Sun, Tang. Single Image Haze Removal Using Dark Channel Prior. IEEE TPAMI, 2011.
- He, Sun, Tang. Guided Image Filtering. IEEE TPAMI, 2013.
- Lee et al. A review on dark channel prior based image dehazing algorithms. EURASIP JIVP, 2016. 
