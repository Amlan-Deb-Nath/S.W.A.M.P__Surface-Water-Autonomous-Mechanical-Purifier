// ==========================================================
// MOTOR CONTROL (BTS7960) + NON-BLOCKING SMOOTH STOP
// ==========================================================
// For BTS7960:
//   Forward : RPWM = speed, LPWM = 0
//   Backward: LPWM = speed, RPWM = 0
//
// Smooth stop is NON-BLOCKING:
//   • initSmoothStop() — call once on manual STOP command
//   • tickSmoothStop() — call every loop() iteration to advance the ramp
// This avoids the 160 ms delay() freeze that dropped GPS bytes.
// ==========================================================

// ── Running state (updated by every motor function) ──────────────────────
static int  gRunningSpeed = 0;
static char gRunningDir   = 'S';  // F=fwd, B=back, L=left, R=right, S=stop

// ── Smooth-stop state machine variables ──────────────────────────────────
static bool          gSmoothActive    = false;
static int           gSmoothStep      = 0;   // Counts down from SMOOTH_STEPS-1
static unsigned long gSmoothTimer     = 0;
static int           gSmoothInitSpeed = 0;
static char          gSmoothInitDir   = 'S';

const int SMOOTH_STEPS   = 8;  // Number of deceleration steps
const int SMOOTH_STEP_MS = 40; // ms between steps → 8 × 40 = 320 ms total ramp

// ── Motor Functions ───────────────────────────────────────────────────────
void moveForward() {
  gSmoothActive = false;          // Cancel any in-progress smooth stop
  // Use motorSpeed — set by SPEED: command from ESP32/AI brain before fwd.
  // Autonomous GPS navigation also relies on this path; default is 50 if
  // no SPEED: has been sent yet (motorSpeed initialises to 50 in main file).
  int speed = motorSpeed;
  gRunningSpeed = speed; gRunningDir = 'F';
  analogWrite(L_RPWM, speed); analogWrite(L_LPWM, 0);
  analogWrite(R_RPWM, speed); analogWrite(R_LPWM, 0);
}

void moveBackward() {
  gSmoothActive = false;
  int speed = motorSpeed;
  gRunningSpeed = speed; gRunningDir = 'B';
  analogWrite(L_LPWM, speed); analogWrite(L_RPWM, 0);
  analogWrite(R_LPWM, speed); analogWrite(R_RPWM, 0);
}

void turnLeft() {
  gSmoothActive = false;
  // motorSpeed is pre-set by "SPEED:XX" command before this is called.
  // AI brain sends SPEED:20–55 (zone-matched). Manual sends SPEED:motorSpeed.
  int speed = motorSpeed;
  gRunningSpeed = speed; gRunningDir = 'L';
  analogWrite(L_LPWM, speed); analogWrite(L_RPWM, 0);
  analogWrite(R_RPWM, speed); analogWrite(R_LPWM, 0);
}

void turnRight() {
  gSmoothActive = false;
  int speed = motorSpeed;
  gRunningSpeed = speed; gRunningDir = 'R';
  analogWrite(L_RPWM, speed); analogWrite(L_LPWM, 0);
  analogWrite(R_LPWM, speed); analogWrite(R_RPWM, 0);
}

// Instant hard stop — used by autonomous (GPS precision requires hard stops)
// and as the final step of a smooth stop.
void stopMotors() {
  gSmoothActive = false;
  analogWrite(L_LPWM, 0); analogWrite(L_RPWM, 0);
  analogWrite(R_LPWM, 0); analogWrite(R_RPWM, 0);
  gRunningSpeed = 0; gRunningDir = 'S';
}

// ── Non-blocking Smooth Stop ──────────────────────────────────────────────

// Call once when the manual STOP command is received.
// The actual ramp runs inside tickSmoothStop() each loop() iteration.
void initSmoothStop() {
  if (gRunningSpeed <= 0 || gRunningDir == 'S') {
    stopMotors();  // Already stopped — nothing to ramp
    return;
  }
  gSmoothActive    = true;
  gSmoothStep      = SMOOTH_STEPS - 1; // Start from highest step (near full speed)
  gSmoothInitSpeed = gRunningSpeed;
  gSmoothInitDir   = gRunningDir;
  gSmoothTimer     = millis();
}

// Advance the ramp by one step if SMOOTH_STEP_MS has elapsed.
// Must be called on EVERY loop() iteration — costs only a few microseconds
// when inactive (early return on !gSmoothActive).
void tickSmoothStop() {
  if (!gSmoothActive) return;
  if (millis() - gSmoothTimer < (unsigned long)SMOOTH_STEP_MS) return;

  gSmoothTimer = millis();
  int s = (gSmoothInitSpeed * gSmoothStep) / SMOOTH_STEPS;

  switch (gSmoothInitDir) {
    case 'F':
      analogWrite(L_RPWM, s); analogWrite(L_LPWM, 0);
      analogWrite(R_RPWM, s); analogWrite(R_LPWM, 0);
      break;
    case 'B':
      analogWrite(L_LPWM, s); analogWrite(L_RPWM, 0);
      analogWrite(R_LPWM, s); analogWrite(R_RPWM, 0);
      break;
    case 'L':
      analogWrite(L_LPWM, s); analogWrite(L_RPWM, 0);
      analogWrite(R_RPWM, s); analogWrite(R_LPWM, 0);
      break;
    case 'R':
      analogWrite(L_RPWM, s); analogWrite(L_LPWM, 0);
      analogWrite(R_LPWM, s); analogWrite(R_RPWM, 0);
      break;
  }

  gSmoothStep--;
  if (gSmoothStep < 0) {
    stopMotors();  // Final hard stop guarantees zero output
  }
}

// Returns true while a smooth stop ramp is in progress.
bool isSmoothStopping() {
  return gSmoothActive;
}
