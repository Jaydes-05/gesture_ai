import time
import pyautogui
import medical_viewer

pyautogui.FAILSAFE = False

# Import WebSocket broadcaster
try:
    from websocket_broadcaster import broadcast_gesture
    WEBSOCKET_ENABLED = True
except ImportError:
    WEBSOCKET_ENABLED = False
    def broadcast_gesture(*args, **kwargs):
        pass

# ====== CONFIG ======
DEBOUNCE_TIME = 1.5          # seconds — discrete gestures
DYNAMIC_GESTURE_COOLDOWN = 1.0  # seconds — motion-based gestures

# ====== DYNAMIC GESTURE SET ======
DYNAMIC_GESTURES = {
    "swipe_right", "swipe_left", "swipe_up", "swipe_down",
    "push_forward", "pull_back"
}

# ====== GLOBAL STATE ======
last_action_time = 0
dynamic_gesture_last_time = 0
current_context = "default"
last_action_name: str = ""

# ====== ACTION FUNCTIONS ======

def next_slide():
    pyautogui.press("right")

def prev_slide():
    pyautogui.press("left")

def play_pause():
    pyautogui.press("space")
    time.sleep(1)

def volume_up():
    pyautogui.press("volumeup")

def volume_down():
    pyautogui.press("volumedown")

def scroll_up():
    pyautogui.scroll(200)

def scroll_down():
    pyautogui.scroll(-200)

def no_action():
    pass

def next_track():
    pyautogui.press("nexttrack")

def prev_track():
    pyautogui.press("prevtrack")

# ====== CONTEXT MAPPING ======
CONTEXT_MAP = {
    "presentation": {
        "swipe_right": next_slide,
        "swipe_left": prev_slide,
        "open_palm": no_action,
    },
    "media_player": {
        "open_palm": play_pause,
        "swipe_right": next_track,
        "swipe_left": prev_track,
        "thumbs_up": volume_up,
        "closed_fist": volume_down,
    },
    "browser": {
        "point_up": scroll_up,
        "closed_fist": scroll_down,
    },
    "default": {
        "open_palm": no_action,
        "closed_fist": no_action,
        "thumbs_up": no_action,
        "point_up": no_action,
    },
    "medical_viewer": {
        "swipe_right":   lambda: medical_viewer.viewer.next_image(),
        "swipe_left":    lambda: medical_viewer.viewer.prev_image(),
        "swipe_up":      lambda: medical_viewer.viewer.jump_forward(5),
        "swipe_down":    lambda: medical_viewer.viewer.jump_backward(5),
        "open_palm":     lambda: medical_viewer.viewer.toggle_slideshow(),
        "closed_fist":   lambda: medical_viewer.viewer.zoom_toggle(),
        "pinch":         None,   # handled as continuous gesture in gesture_engine
        "thumbs_up":     lambda: medical_viewer.viewer.mark_image(),
        "ok_sign":       lambda: medical_viewer.viewer.confirm_selection(),
        "peace_sign":    lambda: medical_viewer.viewer.exit_zoom_mode(),
        "push_forward":  lambda: medical_viewer.viewer.select_activate(),
        "pull_back":     lambda: medical_viewer.viewer.go_back(),
    },
}

# ====== SET CONTEXT ======
def set_context(context_name: str) -> None:
    global current_context
    if context_name in CONTEXT_MAP:
        current_context = context_name
        print(f"Context set to: {current_context}")
    else:
        print(f"Invalid context: {context_name}")

# ====== DISPATCH FUNCTION ======
def dispatch(gesture: str, is_dynamic: bool = False) -> str:
    """Dispatch *gesture* to the appropriate action for the current context.

    Returns the action name that was executed, or "" if suppressed.
    """
    global last_action_time, dynamic_gesture_last_time, last_action_name

    current_time = time.time()

    # Ignore sentinel / unknown values
    if gesture in ("Unknown", "No Hand", "META_GESTURE_HANDLED",
                   "CONTINUOUS_HANDLED", "PAUSED", "RESUMED", "CANCEL", ""):
        return ""

    # Cooldown check — dynamic gestures use a shorter cooldown
    if is_dynamic:
        if current_time - dynamic_gesture_last_time < DYNAMIC_GESTURE_COOLDOWN:
            return ""
    else:
        if current_time - last_action_time < DEBOUNCE_TIME:
            return ""

    # Look up action
    action = CONTEXT_MAP.get(current_context, {}).get(gesture, None)

    # pinch is handled upstream as a continuous gesture — skip here
    if action is None:
        return ""

    # Execute
    action()

    # Update cooldown timers
    if is_dynamic:
        dynamic_gesture_last_time = current_time
    else:
        last_action_time = current_time

    # Record for overlay / dashboard
    last_action_name = gesture
    print(f"Gesture: {gesture} → Action executed in [{current_context}]")

    # ===== BROADCAST TO WEBSOCKET CLIENTS =====
    if WEBSOCKET_ENABLED:
        try:
            broadcast_gesture(gesture, confidence=1.0, context=current_context)
        except Exception as e:
            print(f"⚠️  WebSocket broadcast failed: {e}")

    # Update dashboard if available
    try:
        from dashboard.server import update_dashboard
        import medical_viewer as _mv
        update_dashboard(gesture, gesture, _mv.viewer.current_index, current_context)
    except Exception:
        pass

    return gesture
