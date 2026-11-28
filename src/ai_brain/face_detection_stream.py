"""
SWAMP Bot — Face Detection Navigation (Test Bench for swamp_brain.py logic)
=============================================================================
Uses the IDENTICAL control architecture as swamp_brain.py so you can
validate the 5-zone steering, physics-based timing, and pause server
behaviour using face detection (no custom YOLO model needed).

Detection method : OpenCV Haar Cascade (frontalface_default)
Object treated   : Largest detected face = "target"

--- 5-Zone Angular Positioning (center = 32%, each side = 17%) ---
    too_left  : 0   - 17% of frame width   (approx 30 deg off-center -> 0.150 s turn)
    left      : 17% - 34% of frame width   (approx 15 deg off-center -> 0.075 s turn)
    center    : 34% - 66% of frame width   (32% wide -> drive forward)
    right     : 66% - 83% of frame width   (approx 15 deg off-center -> 0.075 s turn)
    too_right : 83% - 100% of frame width  (approx 30 deg off-center -> 0.150 s turn)

--- Turn Timing Physics (at TURN_SPEED = 25 PWM) ---
    Measured:  360 deg in 3.0 s measured on hardware
    Turn duration = (zone_angle / 360) * 3.0 s * 0.60 (40% inertia cutoff)
    Ramp-stop: 6 kg hull coasts 320 ms after stopMotors() (~4.96 deg)
               Motor cut early to let inertia complete the final arc.

Temporal Vote Buffer:
    - Last 3 frames stored
    - Action commits when leading action wins >= 1 vote (movement) or >= 2 (stop)

Requirements:
    pip install opencv-python numpy requests

Usage:
    1. Connect PC to 'S.W.A.M.P_BOT' Wi-Fi.
    2. Run:  python face_detection_stream.py
    3. Press 'q' to quit.
"""

import cv2
import urllib.request
import numpy as np
import time
import requests
import threading
from collections import deque
from http.server import HTTPServer, BaseHTTPRequestHandler

# =============================================================================
# 1. Configuration
# =============================================================================
ESP32_IP   = "192.168.4.1"
STREAM_URL = f"http://{ESP32_IP}/capture"
ACTION_URL = f"http://{ESP32_IP}/action"

# Haar Cascade tuning
FACE_SCALE_FACTOR  = 1.1       # Pyramid reduction factor per scale
FACE_MIN_NEIGHBORS = 5         # Higher = more selective (fewer false positives)
FACE_MIN_SIZE      = (60, 60)  # Ignore faces smaller than this (pixels)

# Motor Speed Settings
FWD_SPEED  = 40   # Forward PWM
TURN_SPEED = 25   # Unified turn PWM for ALL zones (left, right, too_left, too_right)
                  # Single constant speed ensures physics-based timing is accurate.

# Physics-based Turn Timing
#
# Calibrated on hardware at PWM 25: 360 deg full rotation in 3.0 s.
#
# INERTIA_FACTOR cuts the motor-on time early so the 6 kg hull's
# mechanical inertia + water drag complete the remaining arc without
# overshooting the target bearing.
#
#   INERTIA_FACTOR = 0.60  (40% early cutoff)
#
# Turn duration formula:
#   t = (zone_angle / 360) x FULL_ROTATION_S x INERTIA_FACTOR
#
# Computed values at PWM 25, 3.0 s/360 deg:
#   left / right      (15 deg zone) : 15/360 x 3.0 x 0.60 = 0.075 s
#   too_left/too_right(30 deg zone) : 30/360 x 3.0 x 0.60 = 0.150 s
#
# Recalibrate FULL_ROTATION_S by timing 360 deg at PWM 25.
# Increase INERTIA_FACTOR (e.g. 0.70, 0.75) if bot still overshoots.
# Decrease INERTIA_FACTOR (e.g. 0.50, 0.45) if bot undershoots.

FULL_ROTATION_S  = 3.0    # Seconds for 360 deg at PWM 25 (measured on hardware)
INERTIA_FACTOR   = 0.60   # Motor cut-off fraction -- hull inertia completes the arc
                           # Range: 0.45 (heavy coast) -- 0.80 (light coast)
COAST_ANGLE_DEG  = 4.96  # Measured: hull coasts ~320 ms at ~40% speed after stopMotors()
                           # = (1 - INERTIA_FACTOR) fraction of correction angle


def turn_duration(zone_angle_deg: float) -> float:
    """Motor-on time (seconds) for zone_angle_deg of rotation at PWM=25.

    Formula:  t = (angle / 360) x FULL_ROTATION_S x INERTIA_FACTOR

    The motor is cut INERTIA_FACTOR fraction into the ideal pulse so
    hull inertia + water drag carry the boat to the correct bearing.

    Computed values (PWM 25, 3.0 s/360deg, INERTIA_FACTOR 0.60):
        left / right       -> 0.075 s
        too_left/too_right -> 0.150 s
    """
    t = (zone_angle_deg / 360.0) * FULL_ROTATION_S * INERTIA_FACTOR
    return max(0.05, t)   # 50 ms minimum guarantees motor physically responds


# Stability / Vote Buffer
VOTE_WINDOW    = 3   # Rolling history length
VOTE_THRESHOLD = 1   # Votes to commit to new direction (1/3 = 33%)

# Rate Limiting & Safety
# MIN_COMMAND_INTERVAL is intentionally short: SPEED: + turn must always
# fire back-to-back. Rate limiting is handled by the vote buffer instead.
MIN_COMMAND_INTERVAL = 0.1   # seconds -- short so SPEED: never gets skipped
HEARTBEAT_INTERVAL   = 2.0

# Pause server port -- different from swamp_brain.py (5051) to allow both to run together
MODE_SERVER_PORT = 5052

# Display colours (BGR)
BOX_COLOR  = (0, 255, 0)
DOT_COLOR  = (0,   0, 255)
LABEL_BG   = (0, 180,   0)
LABEL_TEXT = (255, 255, 255)

# =============================================================================
# 2. Pause / Resume HTTP Server  (identical to swamp_brain.py section 2)
# =============================================================================
_paused          = False
_paused_lock     = threading.Lock()
_was_autonomous  = False  # Set True when AI brain sends PAUSE_AUTO to Arduino
_ai_controlling  = False  # True while AI brain has motor control (GPS auto paused)


class _ModeHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        global _paused, _was_autonomous
        with _paused_lock:
            if self.path == '/pause':
                _paused = True
                _was_autonomous = False
                body = b'{"status":"paused"}'
            elif self.path == '/pause_auto':
                _paused = True
                _was_autonomous = True
                body = b'{"status":"paused_auto"}'
            elif self.path == '/resume':
                _paused = False
                body = b'{"status":"resumed"}'
            else:
                self.send_response(404); self.end_headers(); return
        self.send_response(200)
        self.send_header('Content-Type',  'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin',  '*')
        self.send_header('Access-Control-Allow-Methods', 'POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def log_message(self, fmt, *args):
        pass  # Suppress HTTP noise


def _start_mode_server():
    try:
        HTTPServer(('localhost', MODE_SERVER_PORT), _ModeHandler).serve_forever()
    except OSError as e:
        print(f"[WARN] Mode server port {MODE_SERVER_PORT} failed: {e}")


# =============================================================================
# 3. HTTP Command Transmission  (identical to swamp_brain.py section 3)
# =============================================================================
_last_cmd_sent  = None
_last_sent_time = 0.0
_session        = requests.Session()   # Persistent connection — reuses TCP socket to port 80
                                        # avoids opening a new connection on every command,
                                        # which would overwhelm the ESP32-CAM's 4-slot TCP stack.


def send_command(cmd: str, force: bool = False):
    """Rate-limited ESP32 HTTP command. force=True bypasses rate limiter."""
    global _last_cmd_sent, _last_sent_time
    now     = time.time()
    elapsed = now - _last_sent_time

    is_new      = (cmd != _last_cmd_sent)
    is_stop_now = (cmd == "ai_stop" and _last_cmd_sent != "ai_stop")

    should_send = (
        force or
        (is_new      and elapsed >= MIN_COMMAND_INTERVAL) or
        (elapsed     >= HEARTBEAT_INTERVAL) or
        is_stop_now
    )

    if should_send:
        # Update timestamp BEFORE the request so that a timeout failure still
        # advances the rate-limit clock. Without this, every timeout resets
        # nothing and the next loop fires again immediately, flooding the
        # ESP32-CAM's TCP stack and killing the MJPEG stream.
        _last_sent_time = now
        try:
            r = _session.get(f"{ACTION_URL}?go={cmd}", timeout=0.3)
            if r.status_code == 200:
                reason = "New" if is_new else "Heartbeat"
                print(f"[CMD] {cmd:12s}  ({reason})")
                _last_cmd_sent = cmd
        except requests.exceptions.RequestException as e:
            print(f"[NET ERR] {e}")


# =============================================================================
# 4. Haar Cascade loader
# =============================================================================
_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)
if _cascade.empty():
    raise RuntimeError(
        "haarcascade_frontalface_default.xml not found. "
        "Reinstall: pip install --upgrade opencv-python"
    )


# =============================================================================
# 5. FrameGrabber Thread (Background Stream Fetching)
# =============================================================================
class FrameGrabber:
    """Threaded background frame grabber for ESP32-CAM.
    Attempts MJPEG stream (/stream) first; falls back to snapshot polling (/capture).
    Decouples frame fetching from image processing so perception never blocks network.
    """
    def __init__(self, ip: str = ESP32_IP):
        self.ip = ip
        self.mjpeg_url = f"http://{self.ip}:81/stream"  # Standard ESP32-CAM stream port
        self.mjpeg_alt_url = f"http://{self.ip}/stream" # Alternative stream path
        self.capture_url = f"http://{self.ip}/capture"

        self._frame = None
        self._lock = threading.Lock()
        self._running = True
        self._mode = "NONE"
        self._thread = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()

    def _try_mjpeg(self, url: str) -> bool:
        """Attempt to stream MJPEG continuous frames using JPEG SOI/EOI markers.
        Returns True only if we successfully connected; False if the URL is unreachable.
        On stream disconnect (EOF), exits cleanly so _worker can re-attempt or fall back.
        """
        try:
            req = urllib.request.urlopen(url, timeout=2.0)
            if req.status != 200:
                return False

            print(f"[GRAB] Connected to MJPEG stream: {url}")
            self._mode = "MJPEG"
            bytes_data = b""

            while self._running:
                chunk = req.read(4096)
                if not chunk:
                    # Stream dropped — fall through so _worker retries
                    print("[GRAB] MJPEG stream EOF, will reconnect...")
                    break
                bytes_data += chunk
                a = bytes_data.find(b'\xff\xd8')
                b = bytes_data.find(b'\xff\xd9')
                if a != -1 and b != -1 and b > a:
                    jpg = bytes_data[a:b+2]
                    bytes_data = bytes_data[b+2:]
                    frame = cv2.imdecode(np.frombuffer(jpg, dtype=np.uint8), cv2.IMREAD_COLOR)
                    if frame is not None:
                        with self._lock:
                            self._frame = frame
            return True   # Connected successfully (even if later disconnected)
        except Exception:
            return False  # Could not connect at all

    def _run_snapshot(self):
        """Fallback mode: repeatedly poll snapshot endpoint (/capture)."""
        print(f"[GRAB] Falling back to snapshot polling: {self.capture_url}")
        self._mode = "SNAPSHOT"
        failures = 0
        while self._running:
            try:
                img_resp = urllib.request.urlopen(self.capture_url, timeout=1.0)
                imgnp = np.array(bytearray(img_resp.read()), dtype=np.uint8)
                frame = cv2.imdecode(imgnp, cv2.IMREAD_COLOR)
                if frame is not None:
                    with self._lock:
                        self._frame = frame
                    failures = 0
            except Exception:
                failures += 1
                if failures >= 10:
                    time.sleep(1.0)
                    failures = 0
            time.sleep(0.01)

    def _worker(self):
        """Worker thread loop: try MJPEG (with reconnect on disconnect), then snapshot."""
        # Try each MJPEG URL; if it connects but later drops, retry indefinitely.
        for mjpeg_url in (self.mjpeg_url, self.mjpeg_alt_url):
            connected = self._try_mjpeg(mjpeg_url)
            if connected:
                # Connected at least once — keep reconnecting on drops
                while self._running:
                    print(f"[GRAB] Reconnecting MJPEG: {mjpeg_url}")
                    time.sleep(1.0)
                    self._try_mjpeg(mjpeg_url)
                return
        # Neither MJPEG URL worked at all — fall back to snapshot polling
        self._run_snapshot()

    def read(self):
        """Returns a copy of the latest decoded frame or None."""
        with self._lock:
            return self._frame.copy() if self._frame is not None else None

    def get_mode(self) -> str:
        return self._mode

    def stop(self):
        self._running = False


# =============================================================================
# 6. Main Perception & Navigation Loop
# =============================================================================
def main():
    global _ai_controlling, _was_autonomous

    # Start pause/resume server
    threading.Thread(target=_start_mode_server, daemon=True).start()
    print(f"[INIT] Mode server  ->  localhost:{MODE_SERVER_PORT}/pause | /resume")

    # Start background frame grabber
    print(f"[INIT] Initializing background FrameGrabber for {ESP32_IP}...")
    grabber = FrameGrabber(ESP32_IP)

    print("[INIT] Waiting 3 s for ESP32-CAM to be ready...")
    for i in range(3, 0, -1):
        print(f"        Starting in {i}...", end="\r")
        time.sleep(1)
    print("[READY] Face navigation loop -- press Q to quit")
    print(f"[INFO] TURN_SPEED={TURN_SPEED} PWM  |  360deg={FULL_ROTATION_S}s  |  "
          f"Coast~{COAST_ANGLE_DEG:.2f}deg  |  "
          f"left={turn_duration(15):.3f}s  |  too_left={turn_duration(30):.3f}s")
    print("=" * 60)

    # Temporal vote buffer
    action_history       = deque(maxlen=VOTE_WINDOW)
    committed_action     = "ai_stop"
    committed_turn_time  = 0.0          # Locked at commit time -- not re-read per frame
    committed_turn_speed = TURN_SPEED   # Locked at commit time
    p_turn_time          = 0.0   # tracked for HUD display

    while True:
        # Pause check
        with _paused_lock:
            is_paused = _paused
        if is_paused:
            send_command("ai_stop")
            time.sleep(0.15)
            continue

        # Frame capture via background grabber
        frame = grabber.read()
        if frame is None:
            time.sleep(0.01)
            continue

        frame_h, frame_w = frame.shape[:2]
        frame_cx = frame_w // 2

        # 5-Zone boundaries (center=32%, each side zone=17%)
        z_too_left  = int(frame_w * 0.17)   # x < 17%
        z_left      = int(frame_w * 0.34)   # x < 34%
        z_right     = int(frame_w * 0.66)   # x > 66%
        z_too_right = int(frame_w * 0.83)   # x > 83%

        # Per-zone params: (raw_action, turn_speed, turn_time_s)
        # All zones use TURN_SPEED = 25; duration encodes correction magnitude.
        ZONE_PARAMS = {
            "too_left":  ("ai_left",  TURN_SPEED, turn_duration(30)),  # 0.150 s
            "left":      ("ai_left",  TURN_SPEED, turn_duration(15)),  # 0.075 s
            "center":    ("ai_fwd",   FWD_SPEED,  0.0),
            "right":     ("ai_right", TURN_SPEED, turn_duration(15)),  # 0.075 s
            "too_right": ("ai_right", TURN_SPEED, turn_duration(30)),  # 0.150 s
        }

        # Face detection (replaces YOLO in swamp_brain.py)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        gray = cv2.equalizeHist(gray)

        faces = _cascade.detectMultiScale(
            gray,
            scaleFactor=FACE_SCALE_FACTOR,
            minNeighbors=FACE_MIN_NEIGHBORS,
            minSize=FACE_MIN_SIZE,
            flags=cv2.CASCADE_SCALE_IMAGE,
        )

        best_target  = None
        max_box_area = 0
        face_list    = list(faces) if isinstance(faces, np.ndarray) and len(faces) else []

        for (x, y, w, h) in face_list:
            area = w * h
            if area > max_box_area:
                max_box_area = area
                cx = x + w // 2
                cy = y + h // 2
                best_target = {
                    "box":      (x, y, x + w, y + h),
                    "centroid": (cx, cy),
                    "area":     area,
                    "label":    "Face",
                }

        # Per-frame raw action (5-zone angular positioning)
        if best_target is not None:
            c_x, c_y = best_target["centroid"]

            # Classify into zone
            if c_x < z_too_left:
                zone = "too_left"
            elif c_x < z_left:
                zone = "left"
            elif c_x > z_too_right:
                zone = "too_right"
            elif c_x > z_right:
                zone = "right"
            else:
                zone = "center"

            raw_action, p_turn_speed, p_turn_time = ZONE_PARAMS[zone]

            # Draw detection overlay
            x1, y1, x2, y2 = best_target["box"]
            cv2.rectangle(frame, (x1, y1), (x2, y2), BOX_COLOR, 2)
            cv2.circle(frame, (c_x, c_y), 6, DOT_COLOR, -1)
            label = f"Face [{zone}]  t={p_turn_time:.3f}s"
            (lw, lh), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            cv2.rectangle(frame, (x1, y1 - lh - 8), (x1 + lw + 4, y1), LABEL_BG, -1)
            cv2.putText(frame, label, (x1 + 2, y1 - 4),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, LABEL_TEXT, 1)
        else:
            zone        = "none"
            raw_action  = "ai_stop"
            p_turn_speed = TURN_SPEED   # Default; vote commit uses this if no target
            p_turn_time = 0.0

        # Temporal majority vote
        action_history.append(raw_action)

        vote_counts = {}
        for a in action_history:
            vote_counts[a] = vote_counts.get(a, 0) + 1
        leading_action = max(vote_counts, key=vote_counts.get)
        leading_votes  = vote_counts[leading_action]

        needed_votes = 2 if leading_action == "ai_stop" else VOTE_THRESHOLD
        if leading_action != committed_action and leading_votes >= needed_votes:
            print(f"[VOTE] {committed_action} -> {leading_action} "
                  f"({leading_votes}/{VOTE_WINDOW} votes)")
            committed_action = leading_action
            # Lock turn params at commit time -- zone may drift between frames
            committed_turn_time  = p_turn_time
            committed_turn_speed = p_turn_speed

        # Dispatch navigation command
        if committed_action in ("ai_left", "ai_right", "ai_fwd"):
            # First movement commit -> pause GPS autonomous on Arduino
            if not _ai_controlling:
                _ai_controlling = True
                with _paused_lock:
                    _was_autonomous = True
                try:
                    requests.get(f"{ACTION_URL}?go=PAUSE_AUTO", timeout=0.3)
                    print("[AI] Face tracking active -- GPS AUTO paused")
                except requests.exceptions.RequestException:
                    pass

            if committed_action == "ai_fwd":
                send_command(f"SPEED:{FWD_SPEED}", force=True)  # SPEED must NEVER be skipped
                send_command("ai_fwd", force=True)
            else:  # left or right
                # force=True on BOTH commands: SPEED:25 must arrive before the
                # turn command. If rate-limited, Arduino keeps old motorSpeed
                # (possibly 50 from GPS mode) -> 2x speed -> overshoot.
                send_command(f"SPEED:{committed_turn_speed}", force=True)
                send_command(committed_action,                 force=True)
                time.sleep(committed_turn_time)     # Duration locked at commit time
                send_command("ai_stop",              force=True)  # Hard stop
                action_history.clear()
                committed_action = "ai_stop"

        else:  # "ai_stop"
            send_command("ai_stop")
            # Resume GPS autonomous when face is fully lost
            with _paused_lock:
                resume_auto = _was_autonomous
            if resume_auto and _ai_controlling and \
               len(action_history) == VOTE_WINDOW and \
               all(a == "ai_stop" for a in action_history):
                _ai_controlling = False
                with _paused_lock:
                    _was_autonomous = False
                print("[AI] Face lost -- resuming GPS autonomous path")
                try:
                    requests.get(f"{ACTION_URL}?go=RESUME_AUTO", timeout=0.5)
                except requests.exceptions.RequestException:
                    pass

        # HUD overlay
        # Zone dividers at 17%, 34%, 66%, 83%
        for bx in [z_too_left, z_left, z_right, z_too_right]:
            cv2.line(frame, (bx, 0), (bx, frame_h), (255, 255, 0), 1)

        zone_color = {
            "center":    (0, 255, 0),
            "left":      (0, 220, 255),
            "right":     (0, 220, 255),
            "too_left":  (0, 80, 255),
            "too_right": (0, 80, 255),
            "none":      (180, 180, 180),
        }

        cv2.putText(frame, f"ZONE: {zone}",
                    (20, 35), cv2.FONT_HERSHEY_SIMPLEX, 0.65,
                    zone_color.get(zone, (255, 255, 255)), 2)
        cv2.putText(frame, f"ACT:  {committed_action}",
                    (20, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.85, (0, 255, 0), 2)
        cv2.putText(frame,
                    f"SPD:{TURN_SPEED}  T:{p_turn_time:.3f}s  "
                    f"V:{leading_votes}/{VOTE_WINDOW}  Faces:{len(face_list)}",
                    (20, 95), cv2.FONT_HERSHEY_SIMPLEX, 0.50, (200, 200, 200), 1)

        cv2.imshow("SWAMP Bot | Face Test Bench  [q to quit]", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            send_command("ai_stop")
            grabber.stop()
            break

    cv2.destroyAllWindows()
    print("Stream closed.")


if __name__ == "__main__":
    main()
