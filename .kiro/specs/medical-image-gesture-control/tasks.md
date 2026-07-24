# Implementation Plan: Medical Image Gesture Control

## Overview

Extend the existing Gesture AI system into a fully touchless medical image viewer for sterile clinical environments. The implementation follows the existing pipeline (MediaPipe → Random Forest → motion detection → action dispatch) and adds a new `medical_viewer` context, five new static gestures, four new dynamic gestures, a stability filter, continuous gesture control, a fail-safe mechanism, and a clinical UI overlay.

Tasks are ordered so each step builds on the previous. No code is left orphaned — every component is wired into the main loop by the end.

## Tasks

- [x] 1. Scaffold `medical_viewer.py` with core state and image loading
  - Create `medical_viewer.py` with the `MedicalViewer` class skeleton: `scan_series`, `current_index`, `zoom_active`, `fine_zoom_active`, `zoom_scale`, `slideshow_active`, `slideshow_last_time`, `marked_images`, `brightness_offset`, `patient_id`, and `SLIDESHOW_INTERVAL = 2.0`
  - Implement `load_images(directory: str) -> None`: glob `.jpg`, `.jpeg`, `.png` (case-insensitive), sort alphabetically, populate `scan_series`, set `current_index = 0`
  - Raise `FileNotFoundError("Directory not found: {path}")` for non-existent paths
  - Raise `ValueError("No supported image files found in: {path}")` for directories with no matching files
  - Create the `scans/` directory with a `.gitkeep` placeholder file
  - Expose a module-level singleton: `viewer = MedicalViewer()`
  - _Requirements: 4.1, 4.2, 4.3, 4.4, 4.5_

  - [ ]* 1.1 Write property test for `load_images` ordering and error cases
    - **Property 8: load_images returns files in case-insensitive alphabetical order**
    - **Validates: Requirements 4.1, 4.2**
    - **Property 9: load_images raises correct errors for invalid inputs**
    - **Validates: Requirements 4.3, 4.4**
    - Use `hypothesis` with `st.lists(st.text(...), min_size=1)` and `tempfile.TemporaryDirectory`

- [x] 2. Implement `MedicalViewer` navigation methods
  - Implement `next_image()`: increment `current_index` with wrap-around using `(current_index + 1) % len(scan_series)`, then call `show_image()`
  - Implement `prev_image()`: decrement with wrap-around using `(current_index - 1) % len(scan_series)`, then call `show_image()`
  - Implement `jump_forward(n: int)`: advance by n with wrap-around `(current_index + n) % len(scan_series)`, then call `show_image()`
  - Implement `jump_backward(n: int)`: decrement by n with wrap-around `(current_index - n) % len(scan_series)`, then call `show_image()`
  - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 6.6_

  - [ ]* 2.1 Write property test for navigation index arithmetic
    - **Property 10: Navigation index arithmetic wraps correctly**
    - **Validates: Requirements 6.1–6.6**
    - Use `st.integers(min_value=1, max_value=100)` for series length L, current index I, and jump size n

- [x] 3. Implement `MedicalViewer` display, zoom, slideshow, and marking
  - Implement `show_image()`: read image at `scan_series[current_index]` with `cv2.imread`, apply `apply_brightness()`, apply zoom scale if active, overlay `"Patient ID: {patient_id}"` and `"Scan: {current+1}/{total}"` using `cv2.putText`, render `"MARKED"` indicator if index is in `marked_images`, display in `cv2.imshow("Medical Viewer", ...)`
  - Implement `apply_brightness(image: np.ndarray) -> np.ndarray`: add `brightness_offset` to all channels, clamp to [0, 255] using `np.clip`
  - Implement `zoom_toggle()`: toggle `zoom_active`; when activating, set `zoom_scale = 2.0`; when deactivating, set `zoom_scale = 1.0`; call `show_image()`
  - Implement `exit_zoom_mode()`: set both `zoom_active = False` and `fine_zoom_active = False`, set `zoom_scale = 1.0`, call `show_image()`
  - Implement `toggle_slideshow()`: toggle `slideshow_active`; when activating, record `slideshow_last_time = time.time()`
  - Implement `update()`: if `slideshow_active` and `time.time() - slideshow_last_time >= SLIDESHOW_INTERVAL`, call `next_image()` and reset `slideshow_last_time`
  - Implement `mark_image()`: add `current_index` to `marked_images` (set — idempotent by nature)
  - Implement stub methods `confirm_selection()`, `select_activate()`, `go_back()` (log action name for now)
  - _Requirements: 5.1, 5.2, 5.3, 5.4, 5.5, 5.6, 7.1, 7.2, 7.3, 7.4, 8.1, 8.2, 8.3, 8.4, 9.1, 9.2, 9.3, 16.3, 16.4_

  - [ ]* 3.1 Write property tests for toggle round-trips and mark_image idempotence
    - **Property 11: Slideshow and zoom toggles are idempotent round-trips**
    - **Validates: Requirements 7.1–7.4, 8.1–8.4**
    - **Property 12: mark_image is idempotent**
    - **Validates: Requirements 9.1, 9.2**
    - **Property 17: Brightness adjustment is clamped to [0, 255]**
    - **Validates: Requirements 16.3, 16.4**
    - Use `st.booleans()` for initial toggle state; `st.integers(min_value=0, max_value=99)` for mark index; `st.floats(min_value=-500, max_value=500)` for brightness delta

  - [ ]* 3.2 Write unit tests for `MedicalViewer` in `tests/test_medical_viewer.py`
    - Test `load_images` error cases with non-existent path and empty directory
    - Test `show_image` overlay text content (mock `cv2.imshow` and `cv2.putText`)
    - Test `mark_image` idempotence with repeated calls on the same index
    - Test slideshow timer logic using `unittest.mock.patch` on `time.time`
    - _Requirements: 4.3, 4.4, 5.2, 5.3, 7.2, 9.2_

- [x] 4. Checkpoint — Verify `MedicalViewer` core logic
  - Ensure all tests pass, ask the user if questions arise.

- [x] 5. Register `medical_viewer` context in `action_dispatcher.py`
  - Import `medical_viewer` module at the top of `action_dispatcher.py`
  - Add `"medical_viewer"` entry to `CONTEXT_MAP` with all 12 gesture-to-method lambdas as specified in the design (`swipe_right` → `next_image`, `swipe_left` → `prev_image`, `swipe_up` → `jump_forward(5)`, `swipe_down` → `jump_backward(5)`, `open_palm` → `toggle_slideshow`, `closed_fist` → `zoom_toggle`, `pinch` → `None`, `thumbs_up` → `mark_image`, `ok_sign` → `confirm_selection`, `peace_sign` → `exit_zoom_mode`, `push_forward` → `select_activate`, `pull_back` → `go_back`)
  - Add module-level state: `dynamic_gesture_last_time: float = 0`, `last_action_name: str = ""`
  - Add constant `DYNAMIC_GESTURE_COOLDOWN = 1.0` and set `DYNAMIC_GESTURES = {"swipe_right", "swipe_left", "swipe_up", "swipe_down", "push_forward", "pull_back"}`
  - Update `dispatch(gesture, is_dynamic=False)` signature: apply `DYNAMIC_GESTURE_COOLDOWN` for dynamic gestures, apply existing `DEBOUNCE_TIME` for discrete gestures, store executed action name in `last_action_name`, return the action name string (or `""` if suppressed)
  - Update `set_context()` to accept `"medical_viewer"` as a valid context
  - _Requirements: 1.1, 1.2, 1.3, 3.1–3.13, 10.8_

  - [ ]* 5.1 Write property tests for context registration and debounce
    - **Property 1: Invalid context name leaves context unchanged**
    - **Validates: Requirements 1.3**
    - **Property 6: Medical viewer gesture-to-action mapping is complete and correct**
    - **Validates: Requirements 3.1–3.12**
    - **Property 7: Debounce suppresses repeated discrete actions**
    - **Validates: Requirements 3.13, 10.8**
    - Use `st.text()` filtered to exclude `CONTEXT_MAP` keys for Property 1; `st.sampled_from(list(CONTEXT_MAP["medical_viewer"].keys()))` for Property 6; `st.floats(min_value=0, max_value=5.0)` for Property 7

  - [ ]* 5.2 Extend `tests/test_dispatcher.py` with new context and dynamic cooldown tests
    - Test that `set_context("medical_viewer")` succeeds and prints confirmation
    - Test that `set_context("invalid_xyz")` leaves context unchanged
    - Test that dynamic gestures use the 1.0s cooldown, not the 1.5s debounce
    - Test that `dispatch()` returns the action name string on execution
    - _Requirements: 1.1, 1.2, 1.3, 10.8_

- [x] 6. Update `main.py` to accept `medical_viewer` as a valid `--context` argument
  - Add `"medical_viewer"` to the `choices` list in the `--context` argparse argument
  - Wire `medical_viewer.viewer.update()` call into the main camera loop (called every frame after `dispatch`)
  - _Requirements: 1.4_

- [x] 7. Extend `gesture_engine.py` — upgrade buffers and add new module-level state
  - Raise `CONF_THRESHOLD` from `0.70` to `0.80`
  - Raise `prediction_buffer` maxlen from `5` to `7`
  - Add module-level state: `gesture_duration_tracker: dict = {}`, `stability_counter: int = 0`, `last_stable_gesture: str = ""`, `is_paused: bool = False`, `fine_zoom_active: bool = False`, `current_zoom_scale: float = 1.0`, `brightness_delta: float = 0.0`, `context_switch_cooldown_time: float = 0.0`
  - Add constants: `CONTEXT_SWITCH_COOLDOWN = 3.0`, `STABILITY_REQUIRED = 4`, `PREDICTION_BUFFER_SIZE = 7`
  - Update `position_buffer` entries to store `(x, y, z)` tuples (add z coordinate from `wrist.z`)
  - _Requirements: 10.1, 11.1, 11.2, 11.4_

- [x] 8. Extend `detect_motion()` with vertical and depth gestures
  - Update `detect_motion()` to unpack `(x, y, z)` from `position_buffer` entries
  - Compute `dx`, `dy`, `dz` from oldest to newest buffer entry
  - Add `swipe_up` detection: `dy < -0.12` and `abs(dx) < 0.15`
  - Add `swipe_down` detection: `dy > 0.12` and `abs(dx) < 0.15`
  - Add `push_forward` detection: `dz < -0.10`
  - Add `pull_back` detection: `dz > 0.10`
  - Retain existing `swipe_left`/`swipe_right` logic (check horizontal before vertical)
  - Return `None` if no threshold is exceeded
  - _Requirements: 10.2, 10.3, 10.4, 10.5, 10.6, 10.7_

  - [ ]* 8.1 Write property test for motion detection threshold classification
    - **Property 13: Motion detection classifies all threshold combinations correctly**
    - **Validates: Requirements 10.1–10.7**
    - Use `st.floats(min_value=-1.0, max_value=1.0)` for dx, dy, dz values; construct synthetic position buffers

- [x] 9. Implement `detect_shake()` and `compute_thumb_index_distance()` / `map_distance_to_zoom()`
  - Implement `detect_shake() -> bool`: compute dx between consecutive `position_buffer` entries, count sign alternations, return `True` if ≥ 3 alternations exist
  - Implement `compute_thumb_index_distance(hand_landmarks) -> float`: Euclidean distance between landmark 4 (thumb tip) and landmark 8 (index tip) using x, y coordinates
  - Implement `map_distance_to_zoom(distance: float) -> float`: linearly map `[MIN_DIST, MAX_DIST]` (e.g., `[0.02, 0.30]`) to `[1.0, 4.0]`, clamp result to `[1.0, 4.0]`
  - _Requirements: 15.1, 15.2, 17.1_

  - [ ]* 9.1 Write property tests for shake detection and zoom scale clamping
    - **Property 18: Shake detection requires alternating dx signs**
    - **Validates: Requirements 17.1**
    - **Property 16: Fine zoom scale is clamped to [1.0, 4.0]**
    - **Validates: Requirements 15.1–15.4**
    - Use `st.lists(st.floats(min_value=-0.5, max_value=0.5), min_size=3)` for shake; `st.floats(min_value=0.0, max_value=1.0)` for zoom distance

- [x] 10. Implement Gesture Duration Tracker and meta-gesture context switching
  - In `predict_gesture()`, after resolving the current gesture label, update `gesture_duration_tracker[label] += 1` and reset all other keys to `0`
  - Define `META_GESTURES = {"three_fingers": {"target_context": "medical_viewer", "required_frames": 30}, "peace_sign": {"target_context": "media_player", "required_frames": 30}, "open_palm": {"target_context": "default", "required_frames": 60}}`
  - Check if `gesture_duration_tracker[label] >= META_GESTURES[label]["required_frames"]` and `time.time() - context_switch_cooldown_time >= CONTEXT_SWITCH_COOLDOWN`; if so, call `set_context(target_context)`, reset tracker for that label, update `context_switch_cooldown_time`, and return `"META_GESTURE_HANDLED"` as the gesture label
  - Compute hold progress: `hold_pct = int((gesture_duration_tracker[label] / required_frames) * 100)` for in-progress meta-gestures; include in `extra_state` dict returned by `predict_gesture()`
  - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 2.6, 2.7_

  - [ ]* 10.1 Write property tests for Gesture Duration Tracker and meta-gesture behavior
    - **Property 2: Gesture Duration Tracker increments and resets correctly**
    - **Validates: Requirements 2.1, 11.2**
    - **Property 3: Meta-gesture context switch fires at and above threshold**
    - **Validates: Requirements 2.2, 2.3, 2.4**
    - **Property 4: Meta-gesture cooldown suppresses rapid switches**
    - **Validates: Requirements 2.5**
    - **Property 5: Meta-gesture hold progress percentage is correct**
    - **Validates: Requirements 2.6**
    - Use `st.lists(st.sampled_from(GESTURE_LABELS))` for tracker sequences; `st.integers(min_value=0, max_value=120)` for frame counts; `st.floats(min_value=0, max_value=3.0)` for cooldown intervals

- [x] 11. Implement Gesture Stability Filter in `predict_gesture()`
  - After ML classification, compare the new label to `last_stable_gesture`; if same, increment `stability_counter`; if different, reset `stability_counter = 1` and update `last_stable_gesture`
  - Only forward the gesture to the dispatcher (return it from `predict_gesture`) when `stability_counter >= STABILITY_REQUIRED`
  - Include `"gesture_pending": stability_counter > 0 and stability_counter < STABILITY_REQUIRED` in `extra_state` for the UI overlay `"Gesture Detected..."` indicator
  - Apply `CONF_THRESHOLD = 0.80`: if `max(probs) < 0.80`, set label to `"Unknown"` and do not forward
  - _Requirements: 11.1, 11.2, 11.3, 11.4, 11.5, 11.6_

  - [ ]* 11.1 Write property tests for stability filter and confidence threshold
    - **Property 14: Stability filter forwards gesture only after threshold**
    - **Validates: Requirements 11.2, 11.3**
    - **Property 15: Confidence threshold rejects low-confidence predictions**
    - **Validates: Requirements 11.4**
    - Use `st.integers(min_value=0, max_value=20)` for stability counter values; `st.floats(min_value=0.0, max_value=1.0)` for confidence values

  - [ ]* 11.2 Write unit tests for stability filter state machine in `tests/test_gesture_engine.py`
    - Test that a gesture forwarded only after `STABILITY_REQUIRED` consecutive identical labels
    - Test that a label change mid-sequence resets the counter
    - Test that confidence below 0.80 returns `"Unknown"` regardless of predicted class
    - _Requirements: 11.2, 11.3, 11.4_

- [x] 12. Implement continuous gesture control — Fine Zoom and Brightness
  - In `predict_gesture()`, after stability confirmation:
    - If stable gesture is `"pinch"`: set `fine_zoom_active = True`, call `compute_thumb_index_distance()`, call `map_distance_to_zoom()`, update `current_zoom_scale`, update `medical_viewer.viewer.zoom_scale` and `medical_viewer.viewer.fine_zoom_active`, call `medical_viewer.viewer.show_image()`; return `"CONTINUOUS_HANDLED"` to skip dispatcher
    - If stable gesture is `"open_palm"` and vertical wrist motion is detected (check `dy` from last two position buffer entries): compute brightness delta from `dy * sensitivity_factor` (default `sensitivity_factor = 150`), clamp `medical_viewer.viewer.brightness_offset` to [0, 255], call `medical_viewer.viewer.show_image()`; return `"CONTINUOUS_HANDLED"`
    - If `"pinch"` gesture ends (label changes away from `"pinch"`): set `fine_zoom_active = False` but retain `current_zoom_scale`
  - Include `"zoom_scale": current_zoom_scale` and `"brightness": medical_viewer.viewer.brightness_offset` in `extra_state`
  - _Requirements: 15.1, 15.2, 15.3, 15.4, 15.5, 16.1, 16.2, 16.3, 16.4, 16.5_

- [x] 13. Implement Fail-Safe mechanism
  - In `predict_gesture()`, evaluate fail-safe conditions before stability filter:
    - **Pause trigger**: if `"closed_fist"` has been stable for ≥ 60 frames (`gesture_duration_tracker["closed_fist"] >= 60`), set `is_paused = True`, reset all gesture duration trackers, return `("PAUSED", 0.0, {"is_paused": True})`
    - **Resume**: if `is_paused` and current label is `"open_palm"`, set `is_paused = False`, return `("RESUMED", 0.0, {"is_paused": False})`
    - **Cancel**: if current label is `"open_palm"` and `detect_shake()` returns `True`, reset all gesture duration trackers, reset `stability_counter`, set `last_action_name = ""` in dispatcher, return `("CANCEL", 0.0, {"cancelled": True})`
    - While `is_paused`, skip all further processing and return `("PAUSED", 0.0, {"is_paused": True})`
  - _Requirements: 17.1, 17.2, 17.3, 17.4, 17.5_

- [x] 14. Implement enhanced UI overlay in `predict_gesture()`
  - Render all overlay elements on the camera feed frame using `cv2.putText()` with white text on dark background (font scale 0.7, thickness 2):
    - Line 1 (y=40): `"Gesture: {label}"`
    - Line 2 (y=70): `"Confidence: {int(confidence*100)}%"`
    - Line 3 (y=100): `"Action: {last_action_name}"` (read from `action_dispatcher.last_action_name`)
    - Line 4 (y=130): `"Context: {current_context.upper()}"` (read from `action_dispatcher.current_context`)
    - Line 5 (y=160): `"Patient ID: {viewer.patient_id} | Scan: {viewer.current_index+1}/{len(viewer.scan_series)}"` (only when `current_context == "medical_viewer"`)
    - Line 6 (y=190): `"Zoom: {viewer.zoom_scale:.1f}×"` (only when `fine_zoom_active`)
    - Line 7 (y=220): `"Brightness: {int(viewer.brightness_offset)}"` (only when brightness control is active)
    - Meta-gesture progress (y=250): `"Switching to {target}... ({hold_pct}%)"` (only when `hold_pct > 0`)
    - Pending gesture (y=280): `"Gesture Detected..."` (only when `gesture_pending`)
    - Paused state (centered): `"SYSTEM PAUSED"` in red, large font (scale 2.0)
    - Cancel flash (y=310): `"Gesture Cancelled"` (display for 1 second after cancel event)
  - Draw bounding box around detected hand region using `cv2.rectangle()` with hand landmark min/max x, y coordinates
  - _Requirements: 12.1, 12.2, 12.3, 12.4, 12.5, 12.6, 12.7, 12.8, 17.3, 17.5_

- [x] 15. Checkpoint — Verify gesture engine extensions
  - Ensure all tests pass, ask the user if questions arise.

- [x] 16. Extend `collect_data.py` with five new gesture labels
  - Add new key mappings to the `labels` dict: `ord('7')` → `"peace_sign"`, `ord('8')` → `"ok_sign"`, `ord('9')` → `"pinch"`, `ord('0')` → `"three_fingers"`, `ord('q')` → `"four_fingers"`
  - Retain all existing mappings (`1`–`6`) unchanged
  - Verify the display label overlay (`"Label: {current_label}"`) already works for new labels (no code change needed if existing logic is generic)
  - _Requirements: 13.1, 13.2, 13.3, 13.5_

- [x] 17. Implement optional web dashboard in `dashboard/server.py`
  - Add shared state dict `dashboard_state` and `action_log = deque(maxlen=50)` with a `threading.Lock`
  - Implement `update_dashboard(gesture, action, scan_index, context)` that acquires the lock, updates `dashboard_state`, and appends a timestamped entry to `action_log`
  - Create a Flask app with three routes: `GET /` serving `dashboard/templates/index.html`, `GET /status` returning `jsonify(dashboard_state)`, `GET /logs` returning `jsonify(list(action_log))`
  - Update `dashboard/templates/index.html` to poll `/status` every 2 seconds and display gesture, action, and scan index
  - Call `update_dashboard()` from `action_dispatcher.dispatch()` after each executed action
  - Start the Flask server in a daemon thread from `main.py` when a `--dashboard` flag is passed
  - _Requirements: 18.1, 18.2, 18.3_

  - [ ]* 17.1 Write integration tests for dashboard endpoints in `tests/test_integration.py`
    - Test that `GET /status` returns JSON with keys `gesture`, `action`, `scan_index`, `context`
    - Test that `GET /logs` returns a list of at most 50 entries
    - Test that `update_dashboard()` correctly populates state and log
    - _Requirements: 18.1, 18.2_

- [x] 18. Wire everything together in `main.py` and run integration smoke test
  - Import `medical_viewer` and call `medical_viewer.viewer.load_images("scans")` before the camera loop (with a try/except that prints a warning and continues if `scans/` is empty)
  - Ensure `dispatch(label, is_dynamic=is_dynamic_gesture)` is called with the correct `is_dynamic` flag based on whether the gesture came from `detect_motion()`
  - Call `medical_viewer.viewer.update()` every frame for slideshow timer
  - Pass `extra_state` from `predict_gesture()` to the overlay rendering path
  - Add `--dashboard` flag to argparse; start dashboard thread when flag is set
  - _Requirements: 1.4, 3.1–3.13, 7.2, 15.3, 16.3_

  - [ ]* 18.1 Write full-pipeline integration test in `tests/test_integration.py`
    - Create a synthetic BGR frame (numpy zeros array), call `predict_gesture(frame)`, verify return shape `(frame, label, confidence, extra_state)`
    - Mock `medical_viewer.viewer` with a pre-loaded scan series, dispatch `"swipe_right"` in `"medical_viewer"` context, assert `current_index` advances
    - _Requirements: 3.1, 6.1_

- [x] 19. Final checkpoint — Ensure all tests pass
  - Run `pytest tests/ -v` and confirm all unit, property, and integration tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Property tests use `hypothesis` with `@settings(max_examples=100)` and the tag format `# Feature: medical-image-gesture-control, Property {N}: {property_text}`
- Each property test maps to a named property in the design document's "Correctness Properties" section
- The `scans/` directory is a placeholder — populate it with real JPEG/PNG files before running the full pipeline
- Model retraining (Requirements 13.4, 14.1–14.5) requires manual data collection with `collect_data.py` and execution of `train_model.py`; these are not automated coding tasks and are excluded per workflow constraints
- The `open_palm` disambiguation priority chain (pause resume → shake cancel → brightness → meta-gesture → discrete) is implemented in Task 13 and Task 12 and must be evaluated in that order in `predict_gesture()`
