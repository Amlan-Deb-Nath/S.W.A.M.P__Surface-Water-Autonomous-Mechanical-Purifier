#include <Arduino.h>
#include <Adafruit_QMC5883P.h>
#include <math.h>
#include <TinyGPSPlus.h>
#include <OneWire.h>
#include <DallasTemperature.h>

// ==========================================================
// PIN CONFIGURATIONS
// ==========================================================
// ESP32 Serial Communication Pins (Hardware Serial1)
// Connect ESP32 TX 21 to Mega RX1 (Pin 19)
// Connect ESP32 RX 47 to Mega TX1 (Pin 18)

#define espSerial Serial1

// Sensor Pins of PH, TDS, and Temperature
#define PH_PIN   A0
#define TDS_PIN  A1
#define TEMP_PIN 8   // DS18B20 temperature sensor

// Motor 1 (Left) Pins - BTS7960
const int L_LPWM = 2;
const int L_RPWM = 3;

// Motor 2 (Right) Pins - BTS7960
const int R_LPWM = 4;
const int R_RPWM = 5;

// Motor PWM Speed (0-255).
// Default 50 = autonomous GPS forward speed.
// Overwritten by SPEED:XX from ESP32/AI brain before each AI command.
int motorSpeed = 50;

// ==========================================================
// GLOBAL OBJECTS & VARIABLES
// ==========================================================
TinyGPSPlus gps;    // TX2 and RX2
Adafruit_QMC5883P compass;  // Pin SCA = 20 and PIN SDL 21

OneWire oneWire(TEMP_PIN);
DallasTemperature sensors(&oneWire);

// State Variables
bool isAutonomousActive = false;
bool sendSensorData = false;
unsigned long lastSensorReadTime = 0;
const unsigned long SENSOR_INTERVAL = 1000; // Send sensor data every 1s (matches frontend poll rate)

// Corner GPS Coordinates for the Rectangular Coverage Area
// Layout:  A ---- B
//          |      |
//          D ---- C
// Set via serial commands: SET_A:lat,lon  SET_B:lat,lon  SET_C:lat,lon  SET_D:lat,lon
double corner_lat[4] = {0, 0, 0, 0}; // A=0, B=1, C=2, D=3
double corner_lon[4] = {0, 0, 0, 0};
bool   cornerSet[4]  = {false, false, false, false};

// Dynamically generated boustrophedon (lawnmower) coverage waypoints
#define MAX_WAYPOINTS 200
double wp_lat[MAX_WAYPOINTS]; // Changed to double for precision
double wp_lon[MAX_WAYPOINTS]; // Changed to double for precision
int    totalWaypoints  = 0;
int    current_waypoint = 0;
const double EARTH_RADIUS_M = 6371000.0;

// Autonomous State Machine
enum AutoState { AUTO_IDLE, AUTO_ROTATING, AUTO_MOVING };
AutoState autoState = AUTO_IDLE;
unsigned long autoStateTimer = 0;

// TDS Variables
#define VREF 5.0
#define ADC_RESOLUTION 1023.0
#define SCOUNT 20
int analogBuffer[SCOUNT];
int analogBufferTemp[SCOUNT];
int analogBufferIndex = 0;
bool tdsBufferReady = false;

// pH Calibration
// Formula: ph_calibration_value = known_pH + 5.70 × sensor_voltage_at_that_pH
// For DFRobot Gravity pH sensor: pH 7 buffer → ~2.5V → 7.0 + (5.70 × 2.5) = 21.25
// Fine-tune by immersing probe in pH 7 buffer and adjusting until reading = 7.0
float ph_calibration_value = 21.34;

// Forward declarations
void stopMotors();
void initSmoothStop();   // Begin non-blocking ramp-down (manual STOP)
void tickSmoothStop();   // Advance ramp each loop() — costs ~0 µs when idle
bool isSmoothStopping(); // True while ramp is running
void moveForward();
void moveBackward();
void turnLeft();
void turnRight();
float readpH(float temperature);
float readTemperature();
float readTDS(float temperature = 25.0);
int getMedianNum(int bArray[], int iFilterLen);
float readCompassHeading();                // returns float for sub-degree precision
double calculateBearing(double lat1, double lon1, double lat2, double lon2);
bool isWithinWaypointRadius(double carLat, double carLon, double targetLat, double targetLon);
int   getAngleDifference(int current, int target);          // int version (compat)
float getAngleDifferenceF(float current, float target);     // float version (GPS auto)
String getDirectionStr(int azimuth);
void runAutonomousStep();
void readAndSendSensors();
// Path planner
bool allCornersSet();
void generateCoveragePath();
double haversineDistance(double lat1, double lon1, double lat2, double lon2);

void setup() {
  Serial.begin(115200);   // PC Serial Monitor
  espSerial.begin(115200); // ESP32 Comm — upgraded from 9600 for lower command latency
  Serial2.begin(9600);    // GPS (Mega RX2=Pin17, TX2=Pin16)

  // Motor Pins Setup
  pinMode(L_LPWM, OUTPUT);
  pinMode(L_RPWM, OUTPUT);
  pinMode(R_LPWM, OUTPUT);
  pinMode(R_RPWM, OUTPUT);
  stopMotors();

  // Sensors Setup
  pinMode(PH_PIN,   INPUT);
  pinMode(TDS_PIN,  INPUT);
  sensors.begin();  // Start DS18B20 sensor
  
  // Compass Setup
  if (!compass.begin()) {
    Serial.println("Failed to find QMC5883P chip!");
  } else {
    compass.setMode(QMC5883P_MODE_NORMAL);
    compass.setODR(QMC5883P_ODR_50HZ);
    compass.setOSR(QMC5883P_OSR_4);
    compass.setDSR(QMC5883P_DSR_2);
    compass.setRange(QMC5883P_RANGE_2G);
    compass.setSetResetMode(QMC5883P_SETRESET_ON);
  }

  Serial.println("Arduino Mega SWAMP Bot Ready!");
}

void loop() {

  // 0. Advance smooth-stop ramp (non-blocking — costs ~0 µs when idle)
  tickSmoothStop();

  // 1. Constantly feed GPS
  while (Serial2.available() > 0) {
    gps.encode(Serial2.read());
  }


  // 2. Read incoming commands from ESP32
  static char inputBuffer[105]; // Fixed char array to prevent heap fragmentation
  static uint8_t inputIndex = 0;
  
  while (espSerial.available()) {
    char c = espSerial.read();
    if (c == '\n') {
      inputBuffer[inputIndex] = '\0'; // Null terminate the string
      String cmd = String(inputBuffer);
      inputIndex = 0; // Reset for next command
      cmd.trim();
      if (cmd.length() > 0) {
        Serial.print("[Web Command]: ");
        Serial.println(cmd);

        if (cmd == "MANUAL") {
          isAutonomousActive = false;
          stopMotors();
          espSerial.println("MANUAL_OK");
        } else if (cmd == "AUTO") {
          if (!allCornersSet()) {
            Serial.println("[AUTO ERR]: Set all 4 corners first (SET_A/B/C/D:lat,lon)");
            espSerial.println("ERR:Corners not set");
          } else {
            generateCoveragePath();
            if (totalWaypoints > 0) {
              current_waypoint = 0;
              autoState = AUTO_IDLE;
              isAutonomousActive = true;
              espSerial.println("AUTO_STARTED");
            } else {
              Serial.println("[AUTO ERR]: Generated 0 waypoints");
              espSerial.println("ERR:No path generated");
            }
          }
        // PAUSE_AUTO — sent by swamp_brain.py when AI vision takes motor control.
        // Pauses GPS waypoint following WITHOUT clearing waypoints or resetting
        // current_waypoint, so a subsequent RESUME_AUTO command resumes from same point.
        } else if (cmd == "PAUSE_AUTO") {
          if (isAutonomousActive) {
            isAutonomousActive = false;
            stopMotors();
            Serial.println("[AUTO] Paused by AI brain (vision tracking active)");
            espSerial.println("AUTO_PAUSED");
          }
        } else if (cmd == "RESUME_AUTO") {
          if (totalWaypoints > 0) {
            isAutonomousActive = true;
            autoState = AUTO_IDLE;
            Serial.println("[AUTO] Resumed by AI brain");
            espSerial.println("AUTO_RESUMED");
          } else {
            Serial.println("[AUTO] RESUME_AUTO ignored — no path loaded");
            espSerial.println("ERR:No path to resume");
          }
        // Set corner A, B, C, or D: format SET_A:lat,lon
        } else if (cmd.startsWith("SET_A:") || cmd.startsWith("SET_B:") ||
                   cmd.startsWith("SET_C:") || cmd.startsWith("SET_D:")) {
          char corner = cmd.charAt(4);          // 'A', 'B', 'C', or 'D'
          int  idx    = corner - 'A';           // 0, 1, 2, or 3
          String data = cmd.substring(6);
          int commaIdx = data.indexOf(',');
          if (commaIdx > 0 && idx >= 0 && idx <= 3) {
            corner_lat[idx] = data.substring(0, commaIdx).toDouble();
            corner_lon[idx] = data.substring(commaIdx + 1).toDouble();
            cornerSet[idx]  = true;
            Serial.print("[Corner "); Serial.print(corner);
            Serial.print("]: "); Serial.print(corner_lat[idx], 6);
            Serial.print(", "); Serial.println(corner_lon[idx], 6);
            espSerial.print("CORNER_OK:"); espSerial.println(corner);
          } else {
            espSerial.println("ERR:Bad corner format");
          }
        } else if (cmd.startsWith("SPEED:")) {
          int newSpeed = cmd.substring(6).toInt();
          if (newSpeed >= 20 && newSpeed <= 80) { // Range covers AI brain (20-55) and manual (up to 80)
            motorSpeed = newSpeed;
            Serial.print("Speed updated to: ");
            Serial.println(motorSpeed);
          } else {
            Serial.print("[WARN] Speed "); Serial.print(newSpeed); Serial.println(" out of range (20-80). Ignored.");
          }
        } else if (cmd == "START_SENSOR") {
          sendSensorData = true;
          Serial.println("*** [Fetch Data] ENABLED — Sensor streaming ON ***");
        } else if (cmd == "STOP_SENSOR") {
          sendSensorData = false;
          Serial.println("*** [Fetch Data] DISABLED — Sensor streaming OFF ***");
        } 
        // ── Manual directional commands (uppercase — from web UI joystick) ──
        // Disables autonomous mode automatically.
        else if (cmd == "FORWARD")  { isAutonomousActive = false; moveForward(); }
        else if (cmd == "BACKWARD") { isAutonomousActive = false; moveBackward(); }
        else if (cmd == "LEFT")     { isAutonomousActive = false; turnLeft(); }
        else if (cmd == "RIGHT")    { isAutonomousActive = false; turnRight(); }
        else if (cmd == "STOP")     { isAutonomousActive = false; initSmoothStop(); }

        // ── AI brain commands (lowercase — sent by swamp_brain.py via ESP32) ──
        // These do NOT disable autonomous GPS mode — the brain runs alongside.
        // The AI brain always sends SPEED:XX first, then the direction command.
        // motorSpeed is already updated by the SPEED: handler above, so the
        // motor functions below will use the correct AI-specified speed.
        else if (cmd == "fwd")      { moveForward(); }
        else if (cmd == "backward") { moveBackward(); }
        else if (cmd == "left")     { turnLeft(); }
        else if (cmd == "right")    { turnRight(); }
        else if (cmd == "stop")     { stopMotors(); } // Hard stop — AI manages timing
      }
    } else if (c != '\r') { // Silently ignore CR from Windows line endings
      if (inputIndex < 100) {
        inputBuffer[inputIndex++] = c;
      } else {
        inputBuffer[inputIndex] = '\0';
        Serial.print("[WARN] Serial buffer overflow, discarding: ");
        Serial.println(inputBuffer);
        inputIndex = 0; // Discard and reset
      }
    }
  }

  // 3. Execute Autonomous Navigation
  if (isAutonomousActive) {
    runAutonomousStep();
  }

  // 4. Continually sample TDS data fast (for median filter)
  static unsigned long analogSampleTimepoint = millis();
  if (millis() - analogSampleTimepoint > 40U) {
    analogSampleTimepoint = millis();
    analogBuffer[analogBufferIndex] = analogRead(TDS_PIN);
    analogBufferIndex++;
    if (analogBufferIndex >= SCOUNT) {
      analogBufferIndex = 0;
      tdsBufferReady = true;
    }
  }

  // 5. Send Sensor Data
  if (sendSensorData && (millis() - lastSensorReadTime >= SENSOR_INTERVAL)) {
    lastSensorReadTime = millis();
    readAndSendSensors();
  }
}