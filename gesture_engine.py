import time
import cv2
import mediapipe as mp
import numpy as np
import pickle
from collections import deque
from pathlib import Path

import action_dispatcher
import medical_viewer as mv

# ====== LOAD MODEL ======
MODEL_PATH = Path("models/gesture_classifier.pkl")
ENCODER_PATH = Path("models/label_encoder.pkl")

with open(MODEL_PATH, "rb") as f:
    model = pickle.load(f)

with open(ENCODER_PATH, "rb") as f:
    label_encoder = pickle.load(f)

# ====== MEDIAPIPE ======
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(max_num_hands=1, min_detection_confidence=0.7,
                       min_tracking_confidence=0.7)
mp_draw = mp.solutions.drawing_utils

# ====== CONSTANTS ======
CONF_THRESHOLD = 0.75           # good balance — model is 97% accurate
PREDICTION_BUFFER_SIZE = 7
STABILITY_REQUIRED = 3
CONTEXT_SWITCH_COOLDOWN = 3.0

# ====== SWIPE DETECTION CONSTANTS ======
# Velocity-based: measures movement over last N frames divided by time
# Only fires when hand moves FAST enough — eliminates tremor/drift false positives
SWIPE_VELOCITY_THRESHOLD = 0.35  # normalized units per second (fast deliberate swipe)
SWIPE_FRAMES = 6                 # look at last 6 frames for velocity
SWIPE_LINEARITY = 0.7            # how straight the swipe must be (0-1)
SWIPE_COOLDOWN = 1.2             # seconds between swipe triggers

# ====== FINE ZOOM ======
ZOOM_MIN_DIST = 0.02
ZOOM_MAX_DIST = 0.30
ZOOM_MIN_SCALE = 1.0
ZOOM_MAX_SCALE = 4.0

# ====== BRIGHTNESS ======
BRIGHTNESS_SENSITIVITY = 200.0
BRIGHTNESS_DY_THRESHOLD = 0.04  # deliberate vertical movement required

# ====== DYNAMIC GESTURE SET ======
DYNAMIC_GESTURES = {"swipe_right", "swipe_left", "swipe_up", "swipe_down"}

# ====== META-GESTURE CONFIG ======
META_GESTURES = {
    "three_fingers": {"target_context": "medical_viewer", "required_frames": 30},
    "peace_sign":    {"target_context": "media_player",   "required_frames": 30},
    "open_palm":     {"target_context": "default",        "required_frames": 60},
}

# ====== BUFFERS ======
prediction_buffer: deque = deque(maxlen=PREDICTION_BUFFER_SIZE)
# Stores (x, y, timestamp) — timestamp enables velocity calculation
position_buffer: deque = deque(maxlen=15)

# ====== MODULE-LEVEL STATE ======
gesture_duration_tracker: dict = {}
stability_counter: int = 0
last_stable_gesture: str = ""
last_dispatched_gesture: str = ""   # tracks what was last fired to prevent re-fire
is_paused: bool = False
fine_zoom_active: bool = False
current_zoom_scale: float = 1.0
brightness_control_active: bool = False
context_switch_cooldown_time: float = 0.0
cancel_flash_time: float = 0.0
last_swipe_time: float = 0.0        # separate swipe cooldown


# ====== NORMALIZATION ======
def normalize_landmarks(landmarks):
    landmarks = np.array(landmarks)
    wrist = landmarks[0:3]
    normalized = landmarks - np.tile(wrist, 21)
    return normalized.reshape(1, -1)


# ====== VELOCITY-BASED SWIPE DETECTION ======
def detect_swipe() -> str | None:
    """
    Detect swipes using velocity over recent frames.
    Only fires when hand moves fast AND in a straight line.
    Completely ignores slow drift and tremor.
    """
    global last_swipe_time

    # Need enough frames
    if len(position_buffer) < SWIPE_FRAMES:
        return None

    # Enforce swipe cooldown
    if time.time() - last_swipe_time < SWIPE_COOLDOWN:
        return None

    # Take last SWIPE_FRAMES entries
    recent = list(position_buffer)[-SWIPE_FRAMES:]
    xs = [p[0] for p in recent]
    ys = [p[1] for p in recent]
    ts = [p[2] for p in recent]

    # Time elapsed
    dt = ts[-1] - ts[0]
    if dt < 0.001:
        return None

    # Total displacement
    dx_total = xs[-1] - xs[0]
    dy_total = ys[-1] - ys[0]

    # Velocity (units per second)
    vx = abs(dx_total) / dt
    vy = abs(dy_total) / dt

    # Must exceed velocity threshold
    if vx < SWIPE_VELOCITY_THRESHOLD and vy < SWIPE_VELOCITY_THRESHOLD:
        return None

    # Linearity check — path must be mostly straight
    # Compute how much the path deviates from a straight line
    total_path = sum(
        abs(xs[i+1] - xs[i]) + abs(ys[i+1] - ys[i])
        for i in range(len(recent) - 1)
    )
    direct_dist = abs(dx_total) + abs(dy_total)
    if total_path < 0.001:
        return None
    linearity = direct_dist / total_path
    if linearity < SWIPE_LINEARITY:
        return None  # too wiggly — not a clean swipe

    # Determine direction — dominant axis wins
    if vx >= vy:
        # Horizontal swipe
        if vx >= SWIPE_VELOCITY_THRESHOLD:
            last_swipe_time = time.time()
            return "swipe_right" if dx_total > 0 else "swipe_left"
    else:
        # Vertical swipe
        if vy >= SWIPE_VELOCITY_THRESHOLD:
            last_swipe_time = time.time()
            return "swipe_up" if dy_total < 0 else "swipe_down"

    return None


# ====== SHAKE DETECTION ======
def detect_shake() -> bool:
    """Return True if position buffer shows rapid alternating direction changes."""
    if len(position_buffer) < 6:
        return False

    recent = list(position_buffer)[-6:]
    xs = [p[0] for p in recent]
    dx_values = [xs[i+1] - xs[i] for i in range(len(xs)-1)]

    alternations = 0
    for i in range(1, len(dx_values)):
        if abs(dx_values[i]) > 0.01 and abs(dx_values[i-1]) > 0.01:
            if (dx_values[i] > 0) != (dx_values[i-1] > 0):
                alternations += 1

    return alternations >= 4  # require 4 alternations for shake


# ====== THUMB-INDEX DISTANCE ======
def compute_thumb_index_distance(hand_landmarks) -> float:
    thumb = hand_landmarks.landmark[4]
    index = hand_landmarks.landmark[8]
    return float(np.sqrt((thumb.x - index.x)**2 + (thumb.y - index.y)**2))


# ====== ZOOM SCALE MAPPING ======
def map_distance_to_zoom(distance: float) -> float:
    if ZOOM_MAX_DIST == ZOOM_MIN_DIST:
        return ZOOM_MIN_SCALE
    ratio = (distance - ZOOM_MIN_DIST) / (ZOOM_MAX_DIST - ZOOM_MIN_DIST)
    scale = ZOOM_MIN_SCALE + ratio * (ZOOM_MAX_SCALE - ZOOM_MIN_SCALE)
    return float(np.clip(scale, ZOOM_MIN_SCALE, ZOOM_MAX_SCALE))


# ====== MAIN PREDICT FUNCTION ======
def predict_gesture(frame):
    global stability_counter, last_stable_gesture, last_dispatched_gesture
    global is_paused, fine_zoom_active, current_zoom_scale
    global brightness_control_active, context_switch_cooldown_time, cancel_flash_time

    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = hands.process(rgb)

    label = "No Hand"
    confidence = 0.0
    extra_state: dict = {
        "zoom_scale": current_zoom_scale,
        "brightness": mv.viewer.brightness_offset,
        "hold_progress": 0,
        "hold_target": "",
        "gesture_pending": False,
        "is_paused": is_paused,
        "cancelled": False,
    }

    if not result.multi_hand_landmarks:
        # No hand — reset dispatch state so next gesture fires fresh
        if last_stable_gesture != "":
            stability_counter = 0
            last_stable_gesture = ""
            last_dispatched_gesture = ""

    if result.multi_hand_landmarks:
        for hand_landmarks in result.multi_hand_landmarks:
            mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)

            # ===== BOUNDING BOX =====
            h_frame, w_frame = frame.shape[:2]
            xs_px = [lm.x * w_frame for lm in hand_landmarks.landmark]
            ys_px = [lm.y * h_frame for lm in hand_landmarks.landmark]
            x1 = max(0, int(min(xs_px)) - 10)
            y1 = max(0, int(min(ys_px)) - 10)
            x2 = min(w_frame, int(max(xs_px)) + 10)
            y2 = min(h_frame, int(max(ys_px)) + 10)
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 255, 255), 2)

            # ===== TRACK POSITION WITH TIMESTAMP =====
            wrist = hand_landmarks.landmark[0]
            position_buffer.append((wrist.x, wrist.y, time.time()))

            # ===== FAIL-SAFE: PAUSED STATE =====
            if is_paused:
                raw_lm = []
                for lm in hand_landmarks.landmark:
                    raw_lm.extend([lm.x, lm.y, lm.z])
                raw_probs = model.predict_proba(normalize_landmarks(np.array(raw_lm)))[0]
                raw_idx = np.argmax(raw_probs)
                if raw_probs[raw_idx] >= CONF_THRESHOLD:
                    raw_label = label_encoder.inverse_transform([raw_idx])[0]
                    if raw_label == "open_palm":
                        is_paused = False
                        extra_state["is_paused"] = False
                        label = "RESUMED"
                        _render_overlay(frame, label, confidence, extra_state)
                        return frame, label, confidence, extra_state
                extra_state["is_paused"] = True
                _render_overlay(frame, "PAUSED", 0.0, extra_state)
                return frame, "PAUSED", 0.0, extra_state

            # ===== SWIPE DETECTION (velocity-based) =====
            swipe = detect_swipe()
            if swipe:
                label = swipe
                confidence = 1.0
                # Reset position buffer so swipe can't re-trigger immediately
                position_buffer.clear()
                _render_overlay(frame, label, confidence, extra_state)
                return frame, label, confidence, extra_state

            # ===== STATIC ML CLASSIFICATION =====
            raw_lm = []
            for lm in hand_landmarks.landmark:
                raw_lm.extend([lm.x, lm.y, lm.z])

            features = normalize_landmarks(np.array(raw_lm))
            probs = model.predict_proba(features)[0]
            max_index = np.argmax(probs)
            confidence = float(probs[max_index])

            if confidence >= CONF_THRESHOLD:
                pred_label = label_encoder.inverse_transform([max_index])[0]
            else:
                pred_label = "Unknown"

            # ===== FAIL-SAFE: SHAKE CANCEL =====
            if pred_label == "open_palm" and detect_shake():
                gesture_duration_tracker.clear()
                stability_counter = 0
                last_dispatched_gesture = ""
                action_dispatcher.last_action_name = ""
                cancel_flash_time = time.time()
                extra_state["cancelled"] = True
                label = "CANCEL"
                _render_overlay(frame, label, confidence, extra_state)
                return frame, label, confidence, extra_state

            # ===== FAIL-SAFE: FIST HOLD PAUSE =====
            # Runs on raw pred_label — counts every frame fist is detected
            if pred_label == "closed_fist":
                gesture_duration_tracker["closed_fist"] = \
                    gesture_duration_tracker.get("closed_fist", 0) + 1
                fist_held = gesture_duration_tracker["closed_fist"]
                if fist_held >= 10:
                    hold_pct = min(100, int((fist_held / 60) * 100))
                    extra_state["hold_progress"] = hold_pct
                    extra_state["hold_target"] = "PAUSE"
                if fist_held >= 60:
                    is_paused = True
                    gesture_duration_tracker.clear()
                    stability_counter = 0
                    last_stable_gesture = ""
                    last_dispatched_gesture = ""
                    extra_state["is_paused"] = True
                    label = "PAUSED"
                    _render_overlay(frame, label, confidence, extra_state)
                    return frame, label, confidence, extra_state
            else:
                # Reset fist counter as soon as any other gesture appears
                gesture_duration_tracker["closed_fist"] = 0

            # ===== PREDICTION SMOOTHING =====
            prediction_buffer.append(pred_label)
            if len(prediction_buffer) == PREDICTION_BUFFER_SIZE:
                smoothed = max(set(prediction_buffer), key=prediction_buffer.count)
            else:
                smoothed = pred_label

            # ===== STABILITY FILTER =====
            if smoothed == last_stable_gesture:
                stability_counter += 1
            else:
                # New gesture — full reset
                stability_counter = 1
                last_stable_gesture = smoothed
                last_dispatched_gesture = ""  # ALWAYS reset on gesture change

            gesture_pending = 0 < stability_counter < STABILITY_REQUIRED
            extra_state["gesture_pending"] = gesture_pending

            # Not stable yet
            if stability_counter < STABILITY_REQUIRED:
                label = smoothed
                _render_overlay(frame, label, confidence, extra_state)
                return frame, label, confidence, extra_state

            # Stable — fire ONCE, then wait for gesture to change
            if smoothed == last_dispatched_gesture:
                label = smoothed
                _render_overlay(frame, label, confidence, extra_state)
                return frame, label, confidence, extra_state

            # First time this stable gesture fires
            last_dispatched_gesture = smoothed
            label = smoothed

            # ===== GESTURE DURATION TRACKER =====
            for key in list(gesture_duration_tracker.keys()):
                if key != label and key != "closed_fist":
                    gesture_duration_tracker[key] = 0
            gesture_duration_tracker[label] = \
                gesture_duration_tracker.get(label, 0) + 1

            # ===== META-GESTURE CONTEXT SWITCHING =====
            if label in META_GESTURES:
                meta = META_GESTURES[label]
                required = meta["required_frames"]
                held = gesture_duration_tracker[label]
                hold_pct = min(100, int((held / required) * 100))
                extra_state["hold_progress"] = hold_pct
                extra_state["hold_target"] = meta["target_context"]

                if held >= required:
                    now = time.time()
                    if now - context_switch_cooldown_time >= CONTEXT_SWITCH_COOLDOWN:
                        action_dispatcher.set_context(meta["target_context"])
                        gesture_duration_tracker[label] = 0
                        last_dispatched_gesture = ""
                        context_switch_cooldown_time = now
                        label = "META_GESTURE_HANDLED"
                        _render_overlay(frame, label, confidence, extra_state)
                        return frame, label, confidence, extra_state
                # Meta-gesture still building — don't dispatch as normal action
                _render_overlay(frame, label, confidence, extra_state)
                return frame, label, confidence, extra_state

            # ===== CONTINUOUS: FINE ZOOM (pinch) =====
            if label == "pinch":
                fine_zoom_active = True
                dist = compute_thumb_index_distance(hand_landmarks)
                current_zoom_scale = map_distance_to_zoom(dist)
                mv.viewer.zoom_scale = current_zoom_scale
                mv.viewer.fine_zoom_active = True
                mv.viewer.show_image()
                extra_state["zoom_scale"] = current_zoom_scale
                # Allow continuous update — reset dispatched so it keeps updating
                last_dispatched_gesture = ""
                label = "CONTINUOUS_HANDLED"
                _render_overlay(frame, "pinch (zoom)", confidence, extra_state)
                return frame, label, confidence, extra_state
            else:
                if fine_zoom_active:
                    fine_zoom_active = False
                    mv.viewer.fine_zoom_active = False

            # ===== CONTINUOUS: BRIGHTNESS (open_palm + deliberate vertical move) =====
            if label == "open_palm" and len(position_buffer) >= 3:
                # Use average of last 3 frames to reduce noise
                recent = list(position_buffer)[-3:]
                dy = recent[-1][1] - recent[0][1]
                if abs(dy) > BRIGHTNESS_DY_THRESHOLD:
                    brightness_control_active = True
                    delta = -dy * BRIGHTNESS_SENSITIVITY
                    mv.viewer.brightness_offset = float(
                        np.clip(mv.viewer.brightness_offset + delta, 0, 255)
                    )
                    mv.viewer.show_image()
                    extra_state["brightness"] = mv.viewer.brightness_offset
                    last_dispatched_gesture = ""  # allow continuous update
                    label = "CONTINUOUS_HANDLED"
                    _render_overlay(frame, "open_palm (brightness)", confidence, extra_state)
                    return frame, label, confidence, extra_state
                else:
                    brightness_control_active = False

    # ===== RENDER OVERLAY =====
    _render_overlay(frame, label, confidence, extra_state)
    _push_to_dashboard(frame, label, confidence, extra_state)
    return frame, label, confidence, extra_state


def _push_to_dashboard(frame, label: str, confidence: float, extra_state: dict) -> None:
    """Push annotated frame and state to dashboard on every frame."""
    try:
        from dashboard.server import set_camera_frame, update_dashboard
        set_camera_frame(frame)
        update_dashboard(
            gesture=label,
            action=action_dispatcher.last_action_name,
            scan_index=mv.viewer.current_index,
            context=action_dispatcher.current_context,
            confidence=int(confidence * 100),
            zoom_scale=current_zoom_scale,
            brightness=mv.viewer.brightness_offset,
            is_paused=is_paused,
            total_scans=len(mv.viewer.scan_series),
            patient_id=mv.viewer.patient_id,
            hold_progress=extra_state.get("hold_progress", 0),
            hold_target=extra_state.get("hold_target", ""),
            gesture_pending=extra_state.get("gesture_pending", False),
        )
    except Exception:
        pass


def _render_overlay(frame, label: str, confidence: float, extra_state: dict) -> None:
    font = cv2.FONT_HERSHEY_SIMPLEX
    white = (255, 255, 255)
    yellow = (0, 255, 255)
    red = (0, 0, 255)
    green = (0, 255, 0)

    # System paused banner
    if extra_state.get("is_paused") and label == "PAUSED":
        h, w = frame.shape[:2]
        text = "SYSTEM PAUSED"
        (tw, th), _ = cv2.getTextSize(text, font, 2.0, 3)
        cv2.putText(frame, text, ((w - tw) // 2, (h + th) // 2),
                    font, 2.0, red, 3)
        _push_to_dashboard(frame, label, confidence, extra_state)
        return

    # Cancel flash
    if extra_state.get("cancelled") or (time.time() - cancel_flash_time < 1.0):
        cv2.putText(frame, "Gesture Cancelled", (10, 310), font, 0.7, red, 2)

    cv2.putText(frame, f"Gesture: {label}", (10, 40), font, 0.7, white, 2)
    cv2.putText(frame, f"Confidence: {int(confidence * 100)}%", (10, 70), font, 0.7, yellow, 2)
    cv2.putText(frame, f"Action: {action_dispatcher.last_action_name}", (10, 100), font, 0.7, white, 2)
    cv2.putText(frame, f"Context: {action_dispatcher.current_context.upper()}", (10, 130), font, 0.7, green, 2)

    if action_dispatcher.current_context == "medical_viewer" and mv.viewer.scan_series:
        total = len(mv.viewer.scan_series)
        cv2.putText(
            frame,
            f"Patient ID: {mv.viewer.patient_id} | Scan: {mv.viewer.current_index + 1}/{total}",
            (10, 160), font, 0.65, white, 2,
        )

    if extra_state.get("zoom_scale", 1.0) != 1.0:
        cv2.putText(frame, f"Zoom: {extra_state['zoom_scale']:.1f}x",
                    (10, 190), font, 0.7, yellow, 2)

    if mv.viewer.brightness_offset != 0:
        cv2.putText(frame, f"Brightness: {int(mv.viewer.brightness_offset)}",
                    (10, 220), font, 0.7, yellow, 2)

    hold_pct = extra_state.get("hold_progress", 0)
    hold_target = extra_state.get("hold_target", "")
    if hold_pct > 0 and hold_target:
        if hold_target == "PAUSE":
            cv2.putText(frame, f"Hold to pause... ({hold_pct}%)",
                        (10, 250), font, 0.7, red, 2)
        else:
            cv2.putText(frame, f"Switching to {hold_target}... ({hold_pct}%)",
                        (10, 250), font, 0.7, (0, 165, 255), 2)

    if extra_state.get("gesture_pending"):
        cv2.putText(frame, "Gesture Detected...", (10, 280), font, 0.7, yellow, 2)

    _push_to_dashboard(frame, label, confidence, extra_state)
