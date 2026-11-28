# =========================================================================
# SWAMP BOT PERCEPTION & NAVIGATION SYSTEM ("The Brain")
# =========================================================================
# Improvements over v2:
#   1. 5-zone angular positioning  — too_left | left | center | right | too_right
#      gives finer steering resolution than the old 3-zone system.
#   2. Physics-based turn timing   — 360° = 3.0 s measured on hardware at PWM 25.
#      Turn duration = (zone_angle / 360) * 3.0 s * 0.60 (40% inertia cutoff)
#      so the bot stops exactly on target instead of overshooting.
#   3. Unified turn speed          — TURN_SPEED unified to 25 PWM for ALL zones.
#      Single controlled value ensures physics-based timing is precise.
# =========================================================================

import cv2
import time
import requests
import os
import urllib.request
import numpy as np
import threading
from collections import deque
from http.server import HTTPServer, BaseHTTPRequestHandler
from ultralytics import YOLO

# =========================================================================
# 1. Configuration
# =========================================================================
ESP32_IP   = "192.168.4.1"
STREAM_URL = f"http://{ESP32_IP}/capture"
ACTION_URL = f"http://{ESP32_IP}/action"

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(SCRIPT_DIR, "best.pt")

# >>> CHANGE: class IDs your model detects (0 = trash/single-class)
TARGET_CLASSES = [0]

# ── Motor Speed Settings ──────────────────────────────────────────────────
FWD_SPEED       = 40    # Forward PWM
TURN_SPEED      = 20    # Unified turn PWM for ALL zones (left, right, too_left, too_right)
                        # Reduced from 20–55 variable range to a single controlled value
                        # so that the physics-based timing below is precise.

# ── Physics-based Turn Timing ─────────────────────────────────────────────
#
# Calibrated on hardware at PWM 25: 360° full rotation in 3.0 s.
#
# INERTIA_FACTOR cuts the motor-on time early so the 6 kg hull's
# mechanical inertia + water drag complete the remaining arc without
# overshooting the target bearing.
#
#   INERTIA_FACTOR = 0.60  (40% early cutoff)
#   Previously 0.88 (12%) — increased because bot was overshooting.
#
# Turn duration formula:
#   t = (zone_angle / 360) × FULL_ROTATION_S × INERTIA_FACTOR
#
# Computed values at PWM 25, 3.0 s/360°:
#   left / right      (15° zone) : 15/360 × 3.0 × 0.60 = 0.075 s
#   too_left/too_right(30° zone) : 30/360 × 3.0 × 0.60 = 0.150 s
#
# Recalibrate FULL_ROTATION_S by timing 360° at PWM 25.
# Increase INERTIA_FACTOR (e.g. 0.70, 0.75) if bot still overshoots.
# Decrease INERTIA_FACTOR (e.g. 0.50, 0.45) if bot undershoots.

FULL_ROTATION_S = 3.0    # Seconds for 360° at PWM 25 (measured on hardware)
INERTIA_FACTOR  = 0.50   # Motor cut-off fraction — hull inertia completes the arc
                          # Range: 0.45 (heavy coast) – 0.80 (light coast)
COAST_ANGLE_DEG = 4.96   # Measured: hull coasts ~320 ms at ~40% speed after stopMotors()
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

# ── Stability / Vote Buffer ───────────────────────────────────────────────
VOTE_WINDOW     = 3     # Rolling window: last N frames are considered (reduced for faster response)
VOTE_THRESHOLD  = 1     # Minimum votes to commit to a new action (1/3 = 33%)
#   Effect: Movement commands commit on the first valid detection (1 vote).
#   Stopping requires 2 consecutive lost frames (2 votes) to avoid false stops.

# ── Rate Limiting & Safety ──────────────────────────────────────────────────
# MIN_COMMAND_INTERVAL is intentionally short: SPEED: + turn must always
# fire back-to-back. Rate limiting is handled by the vote buffer instead.
MIN_COMMAND_INTERVAL   = 0.1   # seconds — short so SPEED: never gets skipped
HEARTBEAT_INTERVAL     = 2.0   # Keep-alive re-send interval

# Display colours (BGR)
BOX_COLOR  = (0, 255, 0)
DOT_COLOR  = (0,   0, 255)
LABEL_BG   = (0, 180,   0)
LABEL_TEXT = (255, 255, 255)

# ── Mode Control Server ───────────────────────────────────────────────────
MODE_SERVER_PORT = 5051  # localhost:5051/pause  and  /resume

# =========================================================================
# 2. Pause / Resume HTTP Server  (runs in a daemon thread)
#    The web frontend POSTs to localhost:5051/pause when Manual Override
#    is enabled, and to /resume when it is disabled.  While paused, the AI
#    brain sends no movement commands (only a safety "stop").
# =========================================================================
_paused          = False
_paused_lock     = threading.Lock()
_was_autonomous  = False  # Set True when AI brain sends PAUSE_AUTO to Arduino
_ai_controlling  = False  # True while AI brain has motor control (GPS auto paused)


class _ModeHandler(BaseHTTPRequestHandler):
    """Tiny HTTP handler — only responds to POST /pause and POST /resume."""

    def do_POST(self):
        global _paused, _was_autonomous
        with _paused_lock:
            if self.path == '/pause':
                _paused = True
                _was_autonomous = False  # Manual override → not autonomous
                body = b'{"status":"paused"}'
            elif self.path == '/pause_auto':
                # Sent by web UI when autonomous was active before AI override
                _paused = True
                _was_autonomous = True   # Remember to resume AUTO on target loss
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
        """CORS pre-flight so browsers can call from the bot's IP."""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin',  '*')
        self.send_header('Access-Control-Allow-Methods', 'POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def log_message(self, fmt, *args):
        pass  # Suppress request noise in console


def _start_mode_server():
    try:
        server = HTTPServer(('localhost', MODE_SERVER_PORT), _ModeHandler)
        server.serve_forever()
    except OSError as e:
        print(f"[WARN] Mode server on port {MODE_SERVER_PORT} failed: {e}")


# =========================================================================
# 3. HTTP Command Transmission (rate-limited, heartbeat-aware)
# =========================================================================
_last_cmd_sent  = None
_last_sent_time = 0.0
_session        = requests.Session()   # Persistent connection — reuses TCP socket to port 80
                                        # avoids opening a new connection on every command,
                                        # which would overwhelm the ESP32-CAM's 4-slot TCP stack.


def send_command(cmd: str, force: bool = False):
    """Send an HTTP GET action to the ESP32, with rate-limiting and heartbeat.
    Pass force=True to bypass the rate limiter (used for turn direction commands
    that immediately follow a SPEED: command)."""
    global _last_cmd_sent, _last_sent_time
    now     = time.time()
    elapsed = now - _last_sent_time

    is_new      = (cmd != _last_cmd_sent)
    is_stop_now = (cmd == "ai_stop" and _last_cmd_sent != "ai_stop")

    should_send = (
        force or
        (is_new      and elapsed >= MIN_COMMAND_INTERVAL) or
        (elapsed >= HEARTBEAT_INTERVAL) or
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


# =========================================================================
# 4. FrameGrabber Thread (Background Stream Fetching)
# =========================================================================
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


# =========================================================================
# 5. Main Perception & Navigation Loop
# =========================================================================
def main():
    global _ai_controlling, _was_autonomous
    # ── Start mode-control server ─────────────────────────────────────────
    t = threading.Thread(target=_start_mode_server, daemon=True)
    t.start()
    print(f"[INIT] Mode server  →  localhost:{MODE_SERVER_PORT}/pause | /resume")

    # ── Start background frame grabber ───────────────────────────────────
    print(f"[INIT] Initializing background FrameGrabber for {ESP32_IP}...")
    grabber = FrameGrabber(ESP32_IP)

    # ── Load YOLO model ───────────────────────────────────────────────────
    print("[INIT] Loading model...")
    if not os.path.exists(MODEL_PATH):
        print(f"[WARN] '{MODEL_PATH}' not found — falling back to yolov8n.pt")
        model = YOLO("yolov8n.pt")
    else:
        print(f"[INIT] Custom model: {MODEL_PATH}")
        model = YOLO(MODEL_PATH)

    # Apply YOLO speed optimizations
    try:
        model.fuse()
        print("[INIT] YOLO layer fusion applied (model.fuse())")
    except Exception:
        pass

    try:
        import torch
        if torch.cuda.is_available():
            model.to('cuda').half()
            print("[INIT] CUDA GPU detected: enabled FP16 half-precision")
        else:
            print("[INIT] Running on CPU")
    except Exception:
        pass

    print("[INIT] YOLO input resolution tuned to imgsz=320 for maximum FPS")

    # Give ESP32-CAM time to finish booting before the loop starts
    print("[INIT] Waiting 3 s for ESP32-CAM to be ready...")
    for i in range(3, 0, -1):
        print(f"        Starting in {i}...", end="\r")
        time.sleep(1)

    # ── Temporal vote buffer ───────────────────────────────────────────────
    # Holds the last VOTE_WINDOW per-frame raw actions.
    # The "committed" action (what we actually send) only changes when a
    # new direction wins VOTE_THRESHOLD votes, preventing oscillation.
    action_history   = deque(maxlen=VOTE_WINDOW)
    committed_action = "ai_stop"   # Last direction the bot was committed to
    committed_turn_time  = 0.0  # Turn duration locked at commit time (not re-read per frame)
    committed_turn_speed = TURN_SPEED  # Speed locked at commit time

    print("[READY] Perception loop running — press Q to quit")
    print(f"[INFO] TURN_SPEED={TURN_SPEED} PWM  |  360deg={FULL_ROTATION_S}s  |  "
          f"Coast~{COAST_ANGLE_DEG:.2f}deg  |  "
          f"left={turn_duration(15):.3f}s  |  too_left={turn_duration(30):.3f}s")
    print("=" * 60)

    p_turn_time = 0.0   # tracked for HUD display

    while True:
        # ── Pause check ───────────────────────────────────────────────────
        with _paused_lock:
            is_paused = _paused
        if is_paused:
            # Safety: keep sending stop so the bot doesn't drift
            send_command("ai_stop")
            time.sleep(0.15)
            continue   # Skip frame grab — manual override is active

        # ── Frame capture via background grabber ──────────────────────────
        frame = grabber.read()
        if frame is None:
            time.sleep(0.01)
            continue

        frame_h, frame_w, _ = frame.shape
        total_area = frame_h * frame_w
        frame_cx   = frame_w // 2          # Horizontal center

        # ── 5-Zone Angular Position Boundaries (center = 32%, each side = 17%) ─
        # Frame divided into 5 zones:
        #   too_left  : 0    — 17%  of width  (≈30° off-center, fast correction)
        #   left      : 17%  — 34%  of width  (≈15° off-center, gentle correction)
        #   center    : 34%  — 66%  of width  (32% wide — drive forward to collect)
        #   right     : 66%  — 83%  of width  (≈15° off-center, gentle correction)
        #   too_right : 83%  — 100% of width  (≈30° off-center, fast correction)
        #
        # All turns use TURN_SPEED = 25 PWM with physics-based duration.
        z_too_left  = int(frame_w * 0.17)   # x < 17%
        z_left      = int(frame_w * 0.34)   # x < 34%
        z_right     = int(frame_w * 0.66)   # x > 66%
        z_too_right = int(frame_w * 0.83)   # x > 83%

        # ── Per-zone navigation parameters ───────────────────────────────
        # Per-zone params: (raw_action, turn_speed, turn_time_s)
        # All zones use TURN_SPEED = 25; duration encodes correction magnitude.
        ZONE_PARAMS = {
            "too_left":  ("ai_left",  TURN_SPEED, turn_duration(30)),  # 0.150 s
            "left":      ("ai_left",  TURN_SPEED, turn_duration(15)),  # 0.075 s
            "center":    ("ai_fwd",   FWD_SPEED,  0.0),
            "right":     ("ai_right", TURN_SPEED, turn_duration(15)),  # 0.075 s
            "too_right": ("ai_right", TURN_SPEED, turn_duration(30)),  # 0.150 s
        }

        # ── YOLO inference ────────────────────────────────────────────────
        results = model(frame, verbose=False, conf=0.4, imgsz=320)[0]

        best_target  = None
        max_box_area = 0
        p_turn_speed = TURN_SPEED   # Default turn speed (updated below)

        for box in results.boxes:
            cls_id = int(box.cls[0])
            if cls_id not in TARGET_CLASSES:
                continue
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            area = (x2 - x1) * (y2 - y1)
            if area > max_box_area:
                max_box_area = area
                cx = (x1 + x2) // 2
                cy = (y1 + y2) // 2
                best_target = {
                    "box":        (x1, y1, x2, y2),
                    "centroid":   (cx, cy),
                    "area":       area,
                    "confidence": float(box.conf[0]),
                    "label":      model.names[cls_id] if cls_id in model.names else "trash",
                }

        # ── Per-frame raw action (5-zone angular positioning) ────────────
        if best_target is not None:
            c_x, c_y = best_target["centroid"]

            # Classify the trash position into one of 5 angular zones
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

            # Draw detection overlay + zone label
            x1, y1, x2, y2 = best_target["box"]
            cv2.rectangle(frame, (x1, y1), (x2, y2), BOX_COLOR, 2)
            cv2.circle(frame, (c_x, c_y), 6, DOT_COLOR, -1)
            
            label = f"{best_target['label']} {best_target['confidence']:.2f} [{zone}] t={p_turn_time:.3f}s"
            (lw, lh), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.5, 1)
            
            # Ensure label doesn't go off the top of the screen
            ly = max(y1, lh + 12)
            cv2.rectangle(frame, (x1, ly - lh - 8), (x1 + lw + 4, ly), LABEL_BG, -1)
            cv2.putText(frame, label, (x1 + 2, ly - 4),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, LABEL_TEXT, 1)
        else:
            zone       = "none"
            raw_action = "ai_stop"   # No target detected → stay stopped
            p_turn_speed = TURN_SPEED
            p_turn_time  = 0.0

        # ── Temporal majority vote ────────────────────────────────────────
        action_history.append(raw_action)

        vote_counts = {}
        for a in action_history:
            vote_counts[a] = vote_counts.get(a, 0) + 1
        leading_action = max(vote_counts, key=vote_counts.get)
        leading_votes  = vote_counts[leading_action]

        # Stop requires 2 votes out of 3; movement only needs VOTE_THRESHOLD (1).
        needed_votes = 2 if leading_action == "ai_stop" else VOTE_THRESHOLD
        if leading_action != committed_action and leading_votes >= needed_votes:
            print(f"[VOTE] {committed_action} \u2192 {leading_action} "
                  f"({leading_votes}/{VOTE_WINDOW} votes)")
            committed_action = leading_action
            # ── Lock turn params at commit time ────────────────────────────────
            # p_turn_time / p_turn_speed reflect the CURRENT frame's zone.
            # If we re-read them at dispatch the object may have drifted,
            # giving the wrong duration. Lock them here at the moment of commit.
            committed_turn_time  = p_turn_time
            committed_turn_speed = p_turn_speed

        # ── Dispatch navigation command ───────────────────────────────────
        if committed_action in ("ai_left", "ai_right", "ai_fwd"):
            # ── First movement commit → pause GPS autonomous on Arduino ─────
            # swamp_brain.py sends PAUSE_AUTO so the Mega stops runAutonomousStep()
            # WITHOUT clearing current_waypoint, so AUTO later resumes the path.
            if not _ai_controlling:
                _ai_controlling = True
                with _paused_lock:
                    _was_autonomous = True   # Enable resume logic below
                try:
                    requests.get(f"{ACTION_URL}?go=PAUSE_AUTO", timeout=0.3)
                    print("[AI] Vision tracking active — GPS AUTO paused")
                except requests.exceptions.RequestException:
                    pass

            if committed_action == "ai_fwd":
                send_command(f"SPEED:{FWD_SPEED}", force=True)  # force: SPEED must NEVER be skipped
                send_command("ai_fwd", force=True)
            else:  # left or right
                # force=True on BOTH: SPEED: must reach Arduino before the turn command.
                # Without force, the rate limiter can silently drop SPEED:25, leaving
                # the Arduino at its previous motorSpeed (e.g. 50 from GPS mode),
                # causing the bot to turn at 2x the expected speed and overshoot.
                send_command(f"SPEED:{committed_turn_speed}", force=True)
                send_command(committed_action,                 force=True)
                time.sleep(committed_turn_time)    # Duration locked at commit time
                send_command("ai_stop",             force=True)  # Hard stop
                # Reset vote buffer — the turn sleep left stale votes.
                action_history.clear()
                committed_action = "ai_stop"

        else:  # "ai_stop"
            send_command("ai_stop")
            # ── Resume GPS autonomous when target fully lost ────────────────────
            # Only fires when: AI brain was controlling (_ai_controlling), the
            # vote buffer is completely filled with "stop" (target truly gone),
            # and _was_autonomous flag is set (GPS auto was running before).
            with _paused_lock:
                resume_auto = _was_autonomous
            if resume_auto and _ai_controlling and \
               len(action_history) == VOTE_WINDOW and \
               all(a == "ai_stop" for a in action_history):
                _ai_controlling = False
                with _paused_lock:
                    _was_autonomous = False  # Clear to prevent repeat sends
                print("[AI] Target lost — resuming GPS autonomous path")
                try:
                    requests.get(f"{ACTION_URL}?go=RESUME_AUTO", timeout=0.5)
                except requests.exceptions.RequestException:
                    pass

        # ── HUD overlay (5-zone boundaries + telemetry) ──────────────────
        # Draw all 4 zone dividers at 17%, 34%, 66%, 83%
        for bx in [z_too_left, z_left, z_right, z_too_right]:
            cv2.line(frame, (bx, 0), (bx, frame_h), (255, 255, 0), 1)

        # Zone label colour: green=center, yellow=left/right, red=too_left/too_right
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
        cv2.putText(frame, f"SPD:{p_turn_speed}  T:{p_turn_time:.3f}s  V:{leading_votes}/{VOTE_WINDOW}",
                    (20, 95), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (200, 200, 200), 1)

        cv2.imshow("Swamp Bot Brain Feed", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            send_command("ai_stop")
            grabber.stop()
            break

    cv2.destroyAllWindows()
    print("Stream closed.")


if __name__ == "__main__":
    main()