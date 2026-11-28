# =========================================================================
# SWAMP BOT — Object Detection + Data Plotter Launcher Server
# =========================================================================
# Run this script ONCE on your PC before using the web UI.
#   > python launcher.py
#
# Then open the S.W.A.M.P web UI and press "Start Detection" or
# "Launch Plotter" as needed.
# This server listens on http://localhost:5050
# =========================================================================

import subprocess
import sys
import os
import signal
from flask import Flask, jsonify, request
from flask_cors import CORS

app = Flask(__name__)
CORS(app)  # Allow requests from the browser (any origin)

# Absolute path to scripts — same directory as this launcher
SCRIPT_DIR    = os.path.dirname(os.path.abspath(__file__))
BRAIN_SCRIPT  = os.path.join(SCRIPT_DIR, "swamp_brain.py")

# data_plotter.py lives in the top-level analysis folder
PLOTTER_SCRIPT = os.path.join(
    SCRIPT_DIR, "..", "..", "analysis", "data_plotter.py"
)
PLOTTER_SCRIPT = os.path.normpath(PLOTTER_SCRIPT)

# Default CSV save directory: top-level data/raw folder
CSV_DIR = os.path.normpath(os.path.join(SCRIPT_DIR, "..", "..", "data", "raw"))
CSV_FILENAME = "SWAMP_Telemetry_2026-09-17_run.csv"
CSV_PATH = os.path.join(CSV_DIR, CSV_FILENAME)

# Global subprocess handles
_brain_proc:   subprocess.Popen | None = None
_plotter_proc: subprocess.Popen | None = None


# ─── Helpers ──────────────────────────────────────────────────────────────────
def _is_running(proc) -> bool:
    """Returns True if the given subprocess is alive."""
    return proc is not None and proc.poll() is None


# =========================================================================
# BRAIN endpoints (unchanged behaviour)
# =========================================================================
@app.route("/start", methods=["POST", "GET"])
def start_detection():
    global _brain_proc
    if _is_running(_brain_proc):
        return jsonify({"status": "already_running", "pid": _brain_proc.pid}), 200
    try:
        _brain_proc = subprocess.Popen(
            [sys.executable, BRAIN_SCRIPT],
            cwd=SCRIPT_DIR,
            stdout=None,
            stderr=None,
        )
        print(f"[LAUNCHER] Started swamp_brain.py — PID {_brain_proc.pid}")
        return jsonify({"status": "started", "pid": _brain_proc.pid}), 200
    except Exception as e:
        print(f"[LAUNCHER] Failed to start brain: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/stop", methods=["POST", "GET"])
def stop_detection():
    global _brain_proc
    if not _is_running(_brain_proc):
        return jsonify({"status": "not_running"}), 200
    pid = _brain_proc.pid
    try:
        _brain_proc.terminate()
        try:
            _brain_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            _brain_proc.kill()
        print(f"[LAUNCHER] Stopped swamp_brain.py — PID {pid}")
        _brain_proc = None
        return jsonify({"status": "stopped", "pid": pid}), 200
    except Exception as e:
        print(f"[LAUNCHER] Failed to stop brain: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/status", methods=["GET"])
def get_status():
    running = _is_running(_brain_proc)
    return jsonify({
        "running": running,
        "pid":     _brain_proc.pid if running else None,
        "script":  BRAIN_SCRIPT,
    }), 200


# =========================================================================
# PLOTTER endpoints  (new)
# =========================================================================
@app.route("/plotter/start", methods=["POST", "GET"])
def start_plotter():
    """Launch data_plotter.py, pointing it at the live CSV file."""
    global _plotter_proc

    if _is_running(_plotter_proc):
        return jsonify({"status": "already_running", "pid": _plotter_proc.pid}), 200

    if not os.path.exists(PLOTTER_SCRIPT):
        msg = f"data_plotter.py not found at: {PLOTTER_SCRIPT}"
        print(f"[LAUNCHER] {msg}")
        return jsonify({"status": "error", "message": msg}), 500

    # Optional: accept a custom csv path via query param ?csv=<path>
    csv_path = request.args.get("csv", CSV_PATH)

    try:
        _plotter_proc = subprocess.Popen(
            [sys.executable, PLOTTER_SCRIPT, "--csv", csv_path],
            cwd=os.path.dirname(PLOTTER_SCRIPT),
            stdout=None,
            stderr=None,
        )
        print(f"[LAUNCHER] Started data_plotter.py — PID {_plotter_proc.pid}")
        print(f"[LAUNCHER] CSV: {csv_path}")
        return jsonify({
            "status": "started",
            "pid":    _plotter_proc.pid,
            "csv":    csv_path,
        }), 200
    except Exception as e:
        print(f"[LAUNCHER] Failed to start plotter: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/plotter/stop", methods=["POST", "GET"])
def stop_plotter():
    global _plotter_proc
    if not _is_running(_plotter_proc):
        return jsonify({"status": "not_running"}), 200
    pid = _plotter_proc.pid
    try:
        _plotter_proc.terminate()
        try:
            _plotter_proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            _plotter_proc.kill()
        print(f"[LAUNCHER] Stopped data_plotter.py — PID {pid}")
        _plotter_proc = None
        return jsonify({"status": "stopped", "pid": pid}), 200
    except Exception as e:
        print(f"[LAUNCHER] Failed to stop plotter: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/plotter/status", methods=["GET"])
def get_plotter_status():
    running = _is_running(_plotter_proc)
    return jsonify({
        "running": running,
        "pid":     _plotter_proc.pid if running else None,
        "script":  PLOTTER_SCRIPT,
        "csv":     CSV_PATH,
    }), 200


if __name__ == "__main__":
    print("=" * 60)
    print("  S.W.A.M.P Object Detection + Data Plotter Launcher")
    print(f"  Brain script  : {BRAIN_SCRIPT}")
    print(f"  Plotter script: {PLOTTER_SCRIPT}")
    print(f"  Default CSV   : {CSV_PATH}")
    print("  Listening on http://localhost:5050")
    print("  Press Ctrl+C to quit")
    print("=" * 60)
    app.run(host="0.0.0.0", port=5050, debug=False)
