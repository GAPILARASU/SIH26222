#include <WiFi.h>
#include <ArduinoJson.h>
#include <ESP32Servo.h>

// ==========================================
// 1. PIN DEFINITIONS & WIFI (UPDATE THESE!)
// ==========================================
const int TRIG_PIN = 5;       
const int ECHO_PIN = 18;      
const int LED_GREEN = 19;     
const int LED_YELLOW = 21;    
const int LED_RED = 22;       
const int BUZZER_PIN = 23;    
const int SERVO_PIN = 13;     
const int LDR_PIN = 32;  
const int BRAKE_RELEASED = 0;
const int BRAKE_PARTIAL  = 35;
const int BRAKE_FULL     = 90;     // NEW: LDR Analog Pin

const char* ssid = "YOUR_WIFI_NAME";
const char* password = "YOUR_WIFI_PASSWORD";

// ==========================================
// 2. GLOBAL STATE (Controlled by Laptop)
// ==========================================
String ledState = "green";
bool buzzerOn = false;
int buzzerFreq = 800;
int blinkIntervalMs = 800;
int brakeAngle = 0;

unsigned long lastBlinkToggleMs = 0;
bool blinkPhase = true;

WiFiServer server(3333);
WiFiClient client;
Servo brakeServo;

// ==========================================
// 3. SETUP
// ==========================================
void setup() {
  Serial.begin(115200);

  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  pinMode(LED_GREEN, OUTPUT);
  pinMode(LED_YELLOW, OUTPUT);
  pinMode(LED_RED, OUTPUT);
  pinMode(BUZZER_PIN, OUTPUT);
  pinMode(LDR_PIN, INPUT); // Initialize LDR pin
  
  brakeServo.attach(SERVO_PIN);
  brakeServo.write(0);

  Serial.print("Connecting to WiFi...");
  WiFi.begin(ssid, password);
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  
  Serial.println("\nWiFi connected.");
  Serial.print("IP Address: ");
  Serial.println(WiFi.localIP()); 

  server.begin();
}

// ==========================================
// 4. ULTRASONIC SENSOR FUNCTION
// ==========================================
float readDistanceCm() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(2);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);
  
  long duration = pulseIn(ECHO_PIN, HIGH, 30000); 
  if (duration == 0) return -1.0;                 
  return duration * 0.034 / 2;
}

// ==========================================
// 5. HARDWARE EXECUTION FUNCTION 
// ==========================================
void applyIndicators() {
  // Local close-range hard stop is switched off. A dropped link is handled in loop().
  bool linkLost = false; 
  bool tooClose = false; 

  String effectiveLed = ledState;
  bool effectiveBuzzerOn = buzzerOn;
  unsigned int effectiveBuzzerFreq = buzzerFreq;
  unsigned int effectiveBlinkMs = blinkIntervalMs;
  int effectiveBrakeAngle = brakeAngle;

  if (tooClose || linkLost) {
    effectiveLed = "red";
    effectiveBuzzerOn = true;
    effectiveBuzzerFreq = 3000;
    effectiveBlinkMs = 90;          
    effectiveBrakeAngle = BRAKE_FULL;
  }

  digitalWrite(LED_GREEN,  effectiveLed == "green"  ? HIGH : LOW);
  digitalWrite(LED_YELLOW, effectiveLed == "yellow" ? HIGH : LOW);
  digitalWrite(LED_RED,    effectiveLed == "red"    ? HIGH : LOW);

  brakeServo.write(effectiveBrakeAngle);

  unsigned long now = millis();
  if (effectiveBuzzerOn) {
    if (now - lastBlinkToggleMs >= effectiveBlinkMs) {
      lastBlinkToggleMs = now;
      blinkPhase = !blinkPhase;
    }
    if (blinkPhase) {
      tone(BUZZER_PIN, effectiveBuzzerFreq);
    } else {
      noTone(BUZZER_PIN);
    }
  } else {
    noTone(BUZZER_PIN);
  }
}

// ==========================================
// 6. MAIN LOOP (Network & Logic)
// ==========================================
  void loop() {
  if (!client.connected()) {
    client = server.available();
  }

  if (client.connected()) {
    // 1. Read sensors
    float dist = readDistanceCm();
    int lightIntensity = analogRead(LDR_PIN); 
    
    // 2. ALWAYS send telemetry, even if nothing is in front (use 400.0 cm for open space)
    float reportedDist = (dist > 0) ? dist : 400.0; 
    
    String telemetry = "{\"distance_cm\": " + String(reportedDist) + ", \"light_intensity\": " + String(lightIntensity) + "}\n";
    client.print(telemetry);

    // 3. Read incoming commands from laptop
    while (client.available()) {
      String incoming = client.readStringUntil('\n');
      
      StaticJsonDocument<256> doc;
      DeserializationError error = deserializeJson(doc, incoming);
      
      if (!error) {
        ledState = doc["led"].as<String>();
        buzzerOn = doc["buzzer_on"].as<bool>();
        buzzerFreq = doc["buzzer_freq"].as<int>();
        blinkIntervalMs = doc["blink_ms"].as<int>();
        brakeAngle = doc["brake_angle"].as<int>();
      }
    }
  } else {
    // Failsafe if Python script drops
    ledState = "yellow";
    buzzerOn = true;
    buzzerFreq = 1000;
    blinkIntervalMs = 500;
    brakeAngle = 90;
  }

  applyIndicators();
  delay(50);
}