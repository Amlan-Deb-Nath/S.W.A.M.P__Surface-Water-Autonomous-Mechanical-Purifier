// ==========================================================
// AUTONOMOUS NAVIGATION (Non-blocking State Machine)
// ==========================================================
//
// Rotation state machine — 3 phases:
//   BURST  (0 → activeBurstMs)              : motors run, no compass read
//   SETTLE (activeBurstMs → +SETTLE_MS)     : motors stopped, compass stabilises
//   IDLE   (after SETTLE)                   : compass averaged, decide next action
//
// Improvements over v1:
//   • Tolerance tightened from ±20° → ±10° for precise heading lock
//   • Proportional burst: small error → short pulse, large error → long pulse
//     (prevents overshoot on small corrections, fast response on big ones)
//   • Compass averaged over COMPASS_SAMPLES using circular mean
//     (eliminates single-sample noise spikes that cause false corrections)
//   • SETTLE_MS increased to 180 ms to let field fully decay after longer bursts
// ==========================================================

// ── Burst durations scaled by heading error magnitude ────────────────────────
//   Small  (<30°)  : 80 ms  — gentle nudge, avoids overshoot
//   Medium (30–60°): 150 ms — moderate turn
//   Large  (>60°)  : 220 ms — coarse realignment
static unsigned long activeBurstMs = 150UL; // updated each correction cycle

inline unsigned long selectBurstMs(int absError) {
  if (absError > 60) return 220UL;
  if (absError > 30) return 150UL;
  return 80UL;
}

const unsigned long ROTATE_SETTLE_MS = 180UL; // Motor-off settle — slightly longer

// ── Compass averaging ─────────────────────────────────────────────────────────
// 5 samples with circular (sin/cos) mean — immune to wrap-around artefacts
// at 0°/360° boundary. Total overhead ≈ 2.5 ms (500 µs × 5), negligible.
const int COMPASS_SAMPLES = 5;

// ── Heading tolerance ─────────────────────────────────────────────────────────
// ±10° — tight enough for straight-line tracking, loose enough to avoid
// hunting on a moving water surface.
const int HEADING_TOLERANCE_DEG = 10;

// ── GPS Autonomous Motor Speeds ─────────────────────────────────────────────
// These are explicitly set into motorSpeed before each motor call so that
// the AI brain's last SPEED:XX command (20–55 PWM) does NOT bleed into
// GPS autonomous movements after the AI brain hands control back.
const int GPS_AUTO_FWD_SPEED  = 50; // Forward cruising speed (GPS mode)
const int GPS_AUTO_TURN_SPEED = 35; // Heading-correction turn speed (GPS mode)

void runAutonomousStep() {
  // ── Guard: bail immediately if autonomous was disabled externally ───────
  // Prevents one extra cycle that could access stale wp_lat/wp_lon indices.
  if (!isAutonomousActive) { stopMotors(); return; }

  // ── GPS validity AND staleness check ────────────────────────────────
  // isValid() only checks if a fix was ever received — not if it is fresh.
  // age() > 2000 catches a dropped signal mid-mission.
  if (!gps.location.isValid() || gps.location.age() > 2000UL) {
    static unsigned long lastGpsWarn = 0;
    if (millis() - lastGpsWarn > 2000) {
      Serial.println(gps.location.isValid() ? "GPS stale (signal lost)" : "Waiting for GPS lock...");
      lastGpsWarn = millis();
    }
    stopMotors();
    return;
  }

  double currentLat = gps.location.lat();
  double currentLon = gps.location.lng();

  // ── Bounds guard before array access ──────────────────────────────────
  // Prevents out-of-bounds read of wp_lat/wp_lon if current_waypoint drifts
  // past totalWaypoints due to a race between loop() and isAutonomousActive.
  if (current_waypoint >= totalWaypoints) {
    Serial.println("[AUTO] All waypoints done — stopping.");
    isAutonomousActive = false;
    stopMotors();
    return;
  }

  // ── Waypoint arrival check ──────────────────────────────────────────────
  if (isWithinWaypointRadius(currentLat, currentLon, wp_lat[current_waypoint], wp_lon[current_waypoint])) {
    Serial.print("Waypoint "); Serial.print(current_waypoint); Serial.println(" Reached!");
    stopMotors();
    current_waypoint++;
    if (current_waypoint >= totalWaypoints) {
      Serial.println("All waypoints completed!");
      isAutonomousActive = false;
      return;
    }
    autoState = AUTO_IDLE;
    return;
  }

  // ── Rotation state — handle burst and settle phases ───────────────────
  // During BURST and SETTLE phases, return early (no compass read while
  // motors are on or immediately after — EMI corrupts the reading).
  if (autoState == AUTO_ROTATING) {
    unsigned long elapsed = millis() - autoStateTimer;
    if (elapsed < activeBurstMs) {
      // Motor-on phase: motors are already running — just wait
      return;
    } else if (elapsed < activeBurstMs + ROTATE_SETTLE_MS) {
      // Settle phase: stop motors and wait for magnetic field to stabilise
      stopMotors();
      return;
    }
    // Settle complete → fall through to re-read compass and decide
    autoState = AUTO_IDLE;
  }

  // ── Read averaged compass only after motors have fully settled ────────
  // Use float throughout — bearing truncated to int previously lost up to
  // 0.5° precision per cast, compounding with heading int truncation.
  float targetBearing  = (float)calculateBearing(currentLat, currentLon,
                                                  wp_lat[current_waypoint],
                                                  wp_lon[current_waypoint]);
  float currentHeading = readCompassHeading();     // returns float (circular mean)
  float diff           = getAngleDifferenceF(currentHeading, targetBearing);
  float absError       = fabs(diff);

  // ── Throttled Serial debug (every 500 ms) ───────────────────────────────
  // Un-throttled prints (every loop) flood Serial at thousands/sec and
  // waste CPU time that could be used for GPS and sensor tasks.
  static unsigned long lastPrintMs = 0;
  if (millis() - lastPrintMs >= 500UL) {
    lastPrintMs = millis();
    Serial.print("[GPS] Bearing: "); Serial.print(targetBearing, 1);
    Serial.print("  Heading: ");      Serial.print(currentHeading, 1);
    Serial.print("  Err: ");          Serial.println(diff, 1);
  }

  if (absError > (float)HEADING_TOLERANCE_DEG) {
    // Select burst duration proportional to how far off we are
    activeBurstMs = selectBurstMs((int)absError);
    // ── Isolate GPS turn speed from AI brain's last SPEED: setting ────────
    // swamp_brain.py sets motorSpeed to 20–55 before its own turns.
    // If GPS autonomous called turnLeft/Right without resetting motorSpeed,
    // it would inherit the AI brain's last speed (possibly 20 PWM — too slow).
    motorSpeed = GPS_AUTO_TURN_SPEED;
    if (diff > 0.0f) turnRight(); else turnLeft();
    autoStateTimer = millis();
    autoState      = AUTO_ROTATING;
  } else {
    // Within ±10° — aligned, drive forward at GPS autonomous speed
    motorSpeed = GPS_AUTO_FWD_SPEED;
    autoState  = AUTO_MOVING;
    moveForward();
  }
}

// ── Waypoint arrival threshold ────────────────────────────────────────────
// 2.0 m — tighter arrival threshold; boat must be within 2 m of waypoint
const double WAYPOINT_RADIUS_METERS = 2.0;

bool isWithinWaypointRadius(double carLat, double carLon,
                             double targetLat, double targetLon) {
  double lat1Rad = radians(carLat);
  double lon1Rad = radians(carLon);
  double lat2Rad = radians(targetLat);
  double lon2Rad = radians(targetLon);

  double dLat    = lat2Rad - lat1Rad;
  double dLon    = lon2Rad - lon1Rad;
  double meanLat = (lat1Rad + lat2Rad) / 2.0;

  double x = dLon * cos(meanLat);
  double y = dLat;
  double distanceMeters = EARTH_RADIUS_M * sqrt(x * x + y * y);

  return (distanceMeters <= WAYPOINT_RADIUS_METERS);
}

double calculateBearing(double lat1, double lon1, double lat2, double lon2) {
  double phi1        = radians(lat1);
  double phi2        = radians(lat2);
  double deltaLambda = radians(lon2 - lon1);

  double y = sin(deltaLambda) * cos(phi2);
  double x = cos(phi1) * sin(phi2) - sin(phi1) * cos(phi2) * cos(deltaLambda);

  double bearing = degrees(atan2(y, x));
  return fmod((bearing + 360.0), 360.0);
}

// ── Averaged compass reading (circular mean over COMPASS_SAMPLES) ─────────
// Returns float (not int) so bearing comparisons keep sub-degree precision.
// Uses sin/cos accumulation — immune to 0°/360° wrap-around artefacts.
// Falls back to last valid heading on total sensor failure.
float readCompassHeading() {
  static float lastValidHeading = 0.0f;

  float sumSin = 0.0f;
  float sumCos = 0.0f;
  int   validCount = 0;

  for (int i = 0; i < COMPASS_SAMPLES; i++) {
    float gx, gy, gz;
    if (compass.getGaussField(&gx, &gy, &gz)) {
      float rad = atan2(gy, gx);          // raw angle in radians
      sumSin += sin(rad);
      sumCos += cos(rad);
      validCount++;
    }
    delayMicroseconds(500);               // 0.5 ms between samples — negligible
  }

  if (validCount > 0) {
    float avgRad = atan2(sumSin / validCount, sumCos / validCount);
    float azimuth = avgRad * 180.0f / PI; // Keep as float — no int truncation
    if (azimuth < 0.0f) azimuth += 360.0f;
    lastValidHeading = azimuth;
    return azimuth;
  }

  // All samples failed — return last known good heading (no North-snap)
  return lastValidHeading;
}

// Integer version kept for backward compatibility with any direct callers.
int getAngleDifference(int current, int target) {
  int diff = target - current;
  while (diff < -180) diff += 360;
  while (diff >  180) diff -= 360;
  return diff;
}

// Float version used by runAutonomousStep() for sub-degree precision.
// Prevents compounded truncation error from int→float casts.
float getAngleDifferenceF(float current, float target) {
  float diff = target - current;
  while (diff < -180.0f) diff += 360.0f;
  while (diff >  180.0f) diff -= 360.0f;
  return diff;
}
