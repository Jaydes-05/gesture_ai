import base64
import threading
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
from flask import Flask, jsonify, render_template

# ====== SHARED STATE ======
_lock = threading.Lock()

dashboard_state: dict = {
    "gesture": "No Hand",
    "action": "",
    "scan_index": 0,
    "total_scans": 0,
    "context": "default",
    "confidence": 0,
    "zoom_scale": 1.0,
    "brightness": 128,
    "is_paused": False,
    "patient_id": "P1234",
    "hold_progress": 0,
    "hold_target": "",
    "gesture_pending": False,
    "camera_frame": "",   # base64 JPEG
    "scan_frame": "",     # base64 JPEG
}

action_log: deque = deque(maxlen=50)


def _frame_to_b64(frame, width: int = 320) -> str:
    """Resize and encode a BGR frame to base64 JPEG string."""
    if frame is None:
        blank = np.zeros((240, 320, 3), dtype="uint8")
        cv2.putText(blank, "No Feed", (90, 120),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 100, 200), 2)
        frame = blank
    h, w = frame.shape[:2]
    scale = width / w
    resized = cv2.resize(frame, (width, int(h * scale)))
    _, buf = cv2.imencode(".jpg", resized, [cv2.IMWRITE_JPEG_QUALITY, 75])
    return base64.b64encode(buf).decode("utf-8")


# ====== FRAME SETTERS ======
def set_camera_frame(frame) -> None:
    with _lock:
        dashboard_state["camera_frame"] = _frame_to_b64(frame, width=280)


def set_scan_frame(frame) -> None:
    with _lock:
        dashboard_state["scan_frame"] = _frame_to_b64(frame, width=600)


# ====== UPDATE FUNCTION ======
def update_dashboard(gesture: str, action: str, scan_index: int,
                     context: str, **kwargs) -> None:
    with _lock:
        dashboard_state["gesture"] = gesture
        dashboard_state["action"] = action
        dashboard_state["scan_index"] = scan_index
        dashboard_state["context"] = context
        for k, v in kwargs.items():
            if k in dashboard_state:
                dashboard_state[k] = v

        if action and action not in ("", "Unknown", "No Hand"):
            action_log.append({
                "timestamp": datetime.now(timezone.utc).strftime("%H:%M:%S"),
                "gesture": gesture,
                "action": action,
                "context": context,
                "scan_index": scan_index,
            })


# ====== FLASK APP FACTORY ======
def create_app() -> Flask:
    template_dir = Path(__file__).parent / "templates"
    app = Flask(__name__, template_folder=str(template_dir))

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/status")
    def status():
        with _lock:
            snapshot = dict(dashboard_state)
        return jsonify(snapshot)

    @app.route("/logs")
    def logs():
        with _lock:
            entries = list(action_log)
        return jsonify(entries[-20:])

    return app
