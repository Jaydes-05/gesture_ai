# Design Document — Medical Image Gesture Control

## Overview

This feature extends the existing Gesture AI system into a fully touchless medical image viewer for sterile clinical environments. Doctors and radiologists can navigate MRI/CT scan series, control zoom and brightness, switch operational contexts, and manage the system entirely through hand gestures captured via webcam.

The design builds on the existing pipeline — MediaPipe hand tracking → Random Forest classifier → motion detection → action dispatch — by introducing:

- A new `medical_viewer` context with an extended gesture-to-action mapping
- Five new static gestures (`peace_sign`, `ok_sign`, `pinch`, `three_fingers`, `four_fingers`)
- Four new dynamic gestures (`swipe_up`, `swipe_down`, `push_forward`, `pull_back`)
- A Gesture Duration Tracker for meta-gesture context switching
- A Gesture Stability Filter (upgraded prediction buffer + stability counter)
- Continuous gesture control for Fine Zoom (pinch) and Brightness (open_palm + vertical motion)
- A Fail-Safe mechanism (open_palm + shake = cancel; fist hold = pause)
- A new `medical_viewer.py` module for image loading, display, navigation, zoom, marking, and slideshow
- An enhanced UI overlay with clinical metadata, hold-progress indicators, and bounding boxes
- An optional Flask-based web dashboard at `dashboard/server.py`

### Key Design Decisions

1. **Disambiguation of `open_palm`**: `open_palm` serves three roles depending on context and motion. The gesture engine resolves this via a priority chain: (a) if the system is paused, `open_palm` resumes; (b) if lateral shake is detected simultaneously, it triggers the fail-safe cancel; (c) if vertical wrist motion is detected while `open_palm` is stable, it activates continuous brightness control; (d) if `open_palm` is held for ≥60 frames without motion, it triggers a meta-gesture context reset to `"default"`; (e) otherwise, it is dispatched as a discrete `toggle_slideshow()` action. This priority chain is evaluated in `gesture_engine.py` before forwarding to the dispatcher.

2. **Continuous vs. discrete gestures**: Discrete gestures go through the stability filter and debounce. Continuous gestures (`pinch` for Fine Zoom, `open_palm` + vertical motion for brightness) bypass the debounce and are applied every frame while the gesture is active.

3. **Meta-gesture integration**: The Gesture Duration Tracker lives in `gesture_engine.py`. When a meta-gesture threshold is reached, `gesture_engine.py` calls `set_context()` directly and returns a special sentinel value (`"META_GESTURE_HANDLED"`) so the dispatcher skips normal action lookup.

4. **Dynamic gesture cooldown**: A separate 1.0-second cooldown for dynamic gestures (`swipe_*`, `push_forward`, `pull_back`) is maintained in `action_dispatcher.py` alongside the existing 1.5-second general debounce.

---

## Architecture

The system follows a linear pipeline with a new branching layer in `gesture_engine.py` for continuous and meta-gesture handling:

```mermaid
flowchart TD
    CAM[Webcam Frame] --> GE[gesture_engine.py]
    GE --> MD[Motion Detection\nswipe_left/right/up/down\npush_forward/pull_back]
    GE --> SF[Stability Filter\nprediction_buffer size=7\nstability_counter]
    GE --> GDT[Gesture Duration Tracker\nper-gesture frame counter]
    GDT -->|threshold reached| CTX[set_context\nmeta-gesture]
    GDT -->|in progress| OVL[UI Overlay\nhold progress %]
    SF -->|stable gesture| CONT{Continuous\nGesture?}
    CONT -->|pinch| FZ[Fine Zoom\nthumb-index distance → scale]
    CONT -->|open_palm + vertical| BR[Brightness\ndy → brightness delta]
    CONT -->|discrete| AD[action_dispatcher.py]
    MD --> AD
    AD -->|medical_viewer ctx| MV[medical_viewer.py]
    AD -->|other ctx| SYS[pyautogui / system actions]
    MV --> WIN[OpenCV Medical Viewer Window]
    GE --> OVL2[UI Overlay\ncamera feed window]
    FZ --> MV
    BR --> MV
    MV -.->|state| DASH[dashboard/server.py\nFlask HTTP + optional WebSocket]
    AD -.->|log| DASH
```

### Module Responsibilities

| Module | Responsibility |
|---|---|
| `gesture_engine.py` | Hand tracking, landmark extraction, ML classification, motion detection, stability filter, gesture duration tracker, continuous gesture measurement, fail-safe detection, UI overlay rendering |
| `action_dispatcher.py` | Context management, gesture-to-action mapping, debounce (1.5s general, 1.0s dynamic), Medical_Viewer method dispatch |
| `medical_viewer.py` | Image loading, display, navigation, zoom (discrete + fine), brightness, slideshow, image marking, patient metadata overlay |
| `dashboard/server.py` | Flask HTTP server, `/status` and `/logs` endpoints, HTML frontend, optional WebSocket push |
| `main.py` | Entry point, camera loop, wires modules together, argparse |
| `collect_data.py` | Extended to support 5 new gesture labels (keys 7–0, q) |
| `train_model.py` | Unchanged; retraining with extended dataset produces updated `.pkl` files |

---

## Components and Interfaces

### gesture_engine.py — Extended Interface

```python
# New module-level state
gesture_duration_tracker: dict[str, int]   # {gesture_label: frame_count}
stability_counter: int                      # frames current label has been stable
last_stable_gesture: str                    # last gesture forwarded to dispatcher
is_paused: bool                             # fail-safe pause state
fine_zoom_active: bool                      # True while pinch is stable
current_zoom_scale: float                   # 1.0 – 4.0
brightness_delta: float                     # accumulated brightness offset
context_switch_cooldown_time: float         # timestamp of last context switch
CONTEXT_SWITCH_COOLDOWN = 3.0              # seconds

# Upgraded constants
CONF_THRESHOLD = 0.80                       # raised from 0.70
PREDICTION_BUFFER_SIZE = 7                  # raised from 5
STABILITY_REQUIRED = 4                      # frames needed to confirm gesture

# New public functions
def predict_gesture(frame) -> tuple[frame, str, float, dict]:
    """Returns (annotated_frame, gesture_label, confidence, extra_state)
    extra_state keys: zoom_scale, brightness_delta, hold_progress, is_paused"""

def detect_motion() -> str | None:
    """Extended: also detects swipe_up, swipe_down, push_forward, pull_back"""

def detect_shake() -> bool:
    """Returns True if position_buffer shows >= 3 alternating dx sign changes"""

def compute_thumb_index_distance(hand_landmarks) -> float:
    """Euclidean distance between landmark 4 (thumb tip) and landmark 8 (index tip)"""

def map_distance_to_zoom(distance: float) -> float:
    """Maps thumb-index distance [MIN_DIST, MAX_DIST] → zoom scale [1.0, 4.0]"""
```

### action_dispatcher.py — Extended Interface

```python
# New state
dynamic_gesture_last_time: float = 0       # separate cooldown for dynamic gestures
DYNAMIC_GESTURE_COOLDOWN = 1.0             # seconds
last_action_name: str = ""                 # for dashboard / overlay display

DYNAMIC_GESTURES = {
    "swipe_right", "swipe_left", "swipe_up", "swipe_down",
    "push_forward", "pull_back"
}

# Extended CONTEXT_MAP entry
CONTEXT_MAP["medical_viewer"] = {
    "swipe_right":   lambda: medical_viewer.next_image(),
    "swipe_left":    lambda: medical_viewer.prev_image(),
    "swipe_up":      lambda: medical_viewer.jump_forward(5),
    "swipe_down":    lambda: medical_viewer.jump_backward(5),
    "open_palm":     lambda: medical_viewer.toggle_slideshow(),
    "closed_fist":   lambda: medical_viewer.zoom_toggle(),
    "pinch":         None,   # handled as continuous gesture in gesture_engine
    "thumbs_up":     lambda: medical_viewer.mark_image(),
    "ok_sign":       lambda: medical_viewer.confirm_selection(),
    "peace_sign":    lambda: medical_viewer.exit_zoom_mode(),
    "push_forward":  lambda: medical_viewer.select_activate(),
    "pull_back":     lambda: medical_viewer.go_back(),
}

# Extended dispatch signature
def dispatch(gesture: str, is_dynamic: bool = False) -> str:
    """Returns the action name executed, or empty string if suppressed."""
```

### medical_viewer.py — Full Interface

```python
class MedicalViewer:
    # State
    scan_series: list[str]          # ordered list of image file paths
    current_index: int              # zero-based pointer
    zoom_active: bool               # discrete 2× zoom
    fine_zoom_active: bool          # continuous zoom via pinch
    zoom_scale: float               # current scale (1.0 – 4.0)
    slideshow_active: bool          # auto-advance mode
    slideshow_last_time: float      # timestamp of last auto-advance
    SLIDESHOW_INTERVAL = 2.0        # seconds
    marked_images: set[int]         # indices of marked scans
    brightness_offset: float        # additive brightness adjustment (0–255 range)
    patient_id: str                 # displayed in overlay

    # Public methods
    def load_images(self, directory: str) -> None: ...
    def show_image(self) -> None: ...
    def next_image(self) -> None: ...
    def prev_image(self) -> None: ...
    def jump_forward(self, n: int) -> None: ...
    def jump_backward(self, n: int) -> None: ...
    def toggle_slideshow(self) -> None: ...
    def zoom_toggle(self) -> None: ...
    def exit_zoom_mode(self) -> None: ...
    def mark_image(self) -> None: ...
    def confirm_selection(self) -> None: ...
    def select_activate(self) -> None: ...
    def go_back(self) -> None: ...
    def apply_brightness(self, image: np.ndarray) -> np.ndarray: ...
    def update(self) -> None:
        """Called every frame from main loop; handles slideshow timer."""

# Module-level singleton
viewer = MedicalViewer()
```

### dashboard/server.py — Interface

```python
# Shared state (thread-safe via threading.Lock)
dashboard_state = {
    "gesture": "No Hand",
    "action": "",
    "scan_index": 0,
    "context": "default",
}
action_log: deque[dict] = deque(maxlen=50)

# Flask routes
GET /          → HTML frontend (polling every 2s or WebSocket)
GET /status    → JSON: {gesture, action, scan_index, context}
GET /logs      → JSON: last 50 action log entries

# Update function called by action_dispatcher
def update_dashboard(gesture: str, action: str, scan_index: int, context: str) -> None: ...
```

---

## Data Models

### Gesture Duration Tracker

```python
# In gesture_engine.py
gesture_duration_tracker: dict[str, int] = {}
# Key: gesture label string
# Value: number of consecutive frames the gesture has been detected
# Reset to 0 when detected gesture changes
# Example: {"three_fingers": 22, "open_palm": 0}
```

### Meta-Gesture Configuration

```python
META_GESTURES = {
    "three_fingers": {"target_context": "medical_viewer", "required_frames": 30},
    "peace_sign":    {"target_context": "media_player",   "required_frames": 30},
    "open_palm":     {"target_context": "default",        "required_frames": 60},
}
```

### Position Buffer Entry

```python
# Each entry in position_buffer (deque maxlen=10)
(x: float, y: float, z: float)   # wrist landmark coordinates, normalized [0,1]
```

### Action Log Entry (Dashboard)

```python
{
    "timestamp": "2024-01-15T10:23:45.123Z",  # ISO 8601
    "gesture": "swipe_right",
    "action": "next_image",
    "context": "medical_viewer",
    "scan_index": 4
}
```

### MedicalViewer State Snapshot

```python
{
    "scan_series": ["scans/001.jpg", "scans/002.jpg", ...],
    "current_index": 3,
    "zoom_active": False,
    "fine_zoom_active": True,
    "zoom_scale": 2.3,
    "slideshow_active": False,
    "marked_images": {1, 5, 7},
    "brightness_offset": 20.0,
    "patient_id": "P1234"
}
```

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Invalid context name leaves context unchanged

*For any* string that is not a key in `CONTEXT_MAP`, calling `set_context()` with that string should leave `current_context` unchanged.

**Validates: Requirements 1.3**

---

### Property 2: Gesture Duration Tracker increments and resets correctly

*For any* gesture label and any sequence of N consecutive frames where that label is detected, the Gesture Duration Tracker for that label should equal N. When the detected gesture changes to a different label, the tracker for the previous label should reset to 0.

**Validates: Requirements 2.1, 11.2**

---

### Property 3: Meta-gesture context switch fires at and above threshold

*For any* meta-gesture (three_fingers, peace_sign, open_palm) and any frame count at or above its required threshold, the system should switch to the target context. For any frame count strictly below the threshold, no context switch should occur.

**Validates: Requirements 2.2, 2.3, 2.4**

---

### Property 4: Meta-gesture cooldown suppresses rapid switches

*For any* two meta-gesture context switch events, if the second event occurs within 3 seconds of the first, the second switch should be suppressed and the context should remain as set by the first switch.

**Validates: Requirements 2.5**

---

### Property 5: Meta-gesture hold progress percentage is correct

*For any* meta-gesture with a required frame count T and a current frame count C where 0 ≤ C < T, the computed hold progress percentage should equal floor((C / T) * 100).

**Validates: Requirements 2.6**

---

### Property 6: Medical viewer gesture-to-action mapping is complete and correct

*For any* gesture label registered in the `"medical_viewer"` entry of `CONTEXT_MAP`, dispatching that gesture while the context is `"medical_viewer"` should invoke exactly the corresponding `MedicalViewer` method and no other.

**Validates: Requirements 3.1–3.12**

---

### Property 7: Debounce suppresses repeated discrete actions

*For any* discrete gesture dispatched twice within the 1.5-second debounce window, the corresponding action should be executed exactly once. For any two dispatches separated by more than 1.5 seconds, the action should be executed twice.

**Validates: Requirements 3.13, 10.8**

---

### Property 8: load_images returns files in case-insensitive alphabetical order

*For any* directory containing a set of `.jpg`, `.jpeg`, or `.png` files, `load_images()` should return them sorted in case-insensitive alphabetical order, and the current index should be set to 0.

**Validates: Requirements 4.1, 4.2**

---

### Property 9: load_images raises correct errors for invalid inputs

*For any* path that does not exist on the filesystem, `load_images()` should raise `FileNotFoundError`. For any existing directory that contains no `.jpg`, `.jpeg`, or `.png` files, `load_images()` should raise `ValueError`.

**Validates: Requirements 4.3, 4.4**

---

### Property 10: Navigation index arithmetic wraps correctly

*For any* scan series of length L and any current index I, calling `next_image()` should set the index to `(I + 1) % L`, calling `prev_image()` should set the index to `(I - 1) % L`, calling `jump_forward(n)` should set the index to `(I + n) % L`, and calling `jump_backward(n)` should set the index to `(I - n) % L`.

**Validates: Requirements 6.1–6.6**

---

### Property 11: Slideshow and zoom toggles are idempotent round-trips

*For any* initial state of slideshow mode (active or inactive), calling `toggle_slideshow()` twice should return the mode to its original state. The same round-trip property holds for `zoom_toggle()`. Calling `exit_zoom_mode()` should always result in both zoom modes being inactive, regardless of initial state.

**Validates: Requirements 7.1–7.4, 8.1–8.4**

---

### Property 12: mark_image is idempotent

*For any* current index I, calling `mark_image()` any number of times should result in the same marked set as calling it once — the index is either in the set or not, and repeated calls do not add duplicates or change the set size.

**Validates: Requirements 9.1, 9.2**

---

### Property 13: Motion detection classifies all threshold combinations correctly

*For any* position buffer where the computed dx, dy, and dz values are known, `detect_motion()` should return the correct gesture label according to the threshold rules: `swipe_right` if dx > 0.15 and |dy| < 0.10; `swipe_left` if dx < -0.15 and |dy| < 0.10; `swipe_up` if dy < -0.12 and |dx| < 0.15; `swipe_down` if dy > 0.12 and |dx| < 0.15; `push_forward` if dz < -0.10; `pull_back` if dz > 0.10; `None` otherwise.

**Validates: Requirements 10.1–10.7**

---

### Property 14: Stability filter forwards gesture only after threshold

*For any* gesture label and any stability counter value, the gesture should be forwarded to the dispatcher if and only if the counter is greater than or equal to `STABILITY_REQUIRED`. For any counter value below the threshold, the gesture should not be forwarded.

**Validates: Requirements 11.2, 11.3**

---

### Property 15: Confidence threshold rejects low-confidence predictions

*For any* ML classifier output where the maximum class probability is strictly below 0.80, `predict_gesture()` should return `"Unknown"` regardless of which class has the highest probability.

**Validates: Requirements 11.4**

---

### Property 16: Fine zoom scale is clamped to [1.0, 4.0]

*For any* thumb-index distance value (including extreme values near zero or very large), the computed zoom scale returned by `map_distance_to_zoom()` should be within the closed interval [1.0, 4.0].

**Validates: Requirements 15.1–15.4**

---

### Property 17: Brightness adjustment is clamped to [0, 255]

*For any* current brightness value and any brightness delta (positive or negative), the resulting brightness after applying the adjustment should be clamped to the closed interval [0, 255] and should never exceed 255 or fall below 0.

**Validates: Requirements 16.3, 16.4**

---

### Property 18: Shake detection requires alternating dx signs

*For any* position buffer, `detect_shake()` should return `True` if and only if there are at least 3 consecutive sign alternations in the dx sequence computed from consecutive buffer entries. For any buffer with fewer than 3 alternations, it should return `False`.

**Validates: Requirements 17.1**

---

## Error Handling

### Image Loading Errors

- `load_images()` raises `FileNotFoundError` with message `"Directory not found: {path}"` for non-existent paths.
- `load_images()` raises `ValueError` with message `"No supported image files found in: {path}"` for empty/non-image directories.
- Individual image read failures (corrupted files) are logged and skipped; the scan series is built from successfully loaded files only.

### Camera Errors

- If `cap.isOpened()` returns `False`, `main.py` prints an error and exits with code 1.
- If a frame read fails (`ret == False`), the loop continues to the next frame rather than crashing.

### Model Loading Errors

- If `gesture_classifier.pkl` or `label_encoder.pkl` are missing, `gesture_engine.py` raises `FileNotFoundError` at import time with a message directing the user to run `train_model.py`.

### Context Errors

- `set_context()` with an invalid name prints `"Invalid context: {name}"` and leaves `current_context` unchanged.

### Dashboard Errors

- If Flask fails to bind to the configured port, the server logs `"Failed to start dashboard on port {port}: {error}"` and exits with code 1.
- Dashboard state updates are protected by a `threading.Lock` to prevent race conditions between the gesture loop thread and Flask request threads.

### Continuous Gesture Edge Cases

- If `compute_thumb_index_distance()` returns 0 (landmarks coincident), `map_distance_to_zoom()` clamps to 1.0×.
- If brightness adjustment would exceed [0, 255], it is silently clamped — no error is raised.

---

## Testing Strategy

### Dual Testing Approach

Unit tests cover specific examples, edge cases, and error conditions. Property-based tests verify universal properties across all inputs. Both are complementary.

### Property-Based Testing Library

**Hypothesis** (Python) is used for all property-based tests. Each property test is configured with `@settings(max_examples=100)`.

Tag format for each property test:
```
# Feature: medical-image-gesture-control, Property {N}: {property_text}
```

### Unit Tests

Located in `tests/`. Cover:

- `test_dispatcher.py`: context registration, debounce behavior, medical_viewer mapping examples
- `test_normalization.py`: landmark normalization correctness
- `test_medical_viewer.py`: load_images error cases, show_image overlay text, mark_image idempotence examples, slideshow timer
- `test_gesture_engine.py`: stability filter state machine, confidence threshold, motion detection examples, shake detection

### Property Tests

Located in `tests/test_properties.py`. One test per property:

| Test | Property | Library Strategy |
|---|---|---|
| `test_invalid_context_unchanged` | Property 1 | `st.text()` filtered to exclude CONTEXT_MAP keys |
| `test_gesture_duration_tracker` | Property 2 | `st.lists(st.sampled_from(GESTURE_LABELS))` |
| `test_meta_gesture_threshold` | Property 3 | `st.integers(min_value=0, max_value=120)` |
| `test_meta_gesture_cooldown` | Property 4 | `st.floats(min_value=0, max_value=3.0)` |
| `test_hold_progress_percentage` | Property 5 | `st.integers(min_value=0)` |
| `test_gesture_action_mapping` | Property 6 | `st.sampled_from(list(CONTEXT_MAP["medical_viewer"].keys()))` |
| `test_debounce_suppression` | Property 7 | `st.floats(min_value=0, max_value=5.0)` |
| `test_load_images_ordering` | Property 8 | `st.lists(st.text(...), min_size=1)` with temp dirs |
| `test_load_images_errors` | Property 9 | `st.text()` for non-existent paths |
| `test_navigation_wrapping` | Property 10 | `st.integers(min_value=1, max_value=100)` for L, I, n |
| `test_toggle_round_trips` | Property 11 | `st.booleans()` for initial state |
| `test_mark_image_idempotent` | Property 12 | `st.integers(min_value=0, max_value=99)` |
| `test_motion_detection_thresholds` | Property 13 | `st.floats(min_value=-1.0, max_value=1.0)` for dx/dy/dz |
| `test_stability_filter_threshold` | Property 14 | `st.integers(min_value=0, max_value=20)` |
| `test_confidence_threshold` | Property 15 | `st.floats(min_value=0.0, max_value=1.0)` |
| `test_zoom_scale_clamped` | Property 16 | `st.floats(min_value=0.0, max_value=1.0)` |
| `test_brightness_clamped` | Property 17 | `st.floats(min_value=-500, max_value=500)` |
| `test_shake_detection` | Property 18 | `st.lists(st.floats(...))` for position sequences |

### Integration Tests

Located in `tests/test_integration.py`:

- Dashboard `/status` endpoint returns correct JSON shape
- Dashboard `/logs` endpoint returns at most 50 entries
- Full pipeline: webcam frame → gesture → action → viewer state change (using a mock frame)

### Regression Tests

- Existing `test_dispatcher.py` and `test_normalization.py` are extended (not replaced) to cover new context and normalization behavior.
