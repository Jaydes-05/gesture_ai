# Requirements Document

## Introduction

This feature transforms the existing Gesture AI system into a fully touchless, gesture-controlled medical image viewer for use in sterile clinical environments. Doctors and radiologists can navigate MRI/CT scan images, control zoom and brightness, switch operational contexts, and manage the system entirely through hand gestures captured via webcam — with no keyboard or mouse input required. The system extends the existing gesture recognition pipeline (MediaPipe hand tracking + Random Forest classifier + motion detection) by introducing a new `medical_viewer` context, an extended static gesture set, advanced dynamic (motion-based) gestures, continuous gesture control, a gesture-based context switching mechanism with meta-gestures, a gesture stability filter, a fail-safe mechanism, and a UI overlay tailored for clinical use.

## Glossary

- **System**: The Gesture AI application as a whole, including all modules.
- **Gesture_Engine**: The module (`gesture_engine.py`) responsible for hand tracking, landmark extraction, gesture classification, motion detection, and stability filtering.
- **Action_Dispatcher**: The module (`action_dispatcher.py`) responsible for mapping recognized gestures to context-specific actions with debounce logic.
- **Medical_Viewer**: The module (`medical_viewer.py`) responsible for loading, displaying, and navigating medical scan images.
- **Dashboard**: The optional web-based monitoring interface (`dashboard/server.py`) that displays live gesture and action data.
- **Context**: A named operational mode within the Action_Dispatcher that determines which gesture-to-action mappings are active.
- **medical_viewer context**: The Context named `"medical_viewer"` that maps gestures to medical image navigation actions.
- **media_player context**: The Context named `"media_player"` that maps gestures to media playback actions.
- **default context**: The Context named `"default"` used when no specific context is active.
- **Scan Image**: A single medical image file (e.g., JPEG, PNG) representing one frame of an MRI or CT scan series.
- **Scan Series**: The ordered collection of all Scan Images loaded from the `/scans` directory.
- **Current Index**: The zero-based integer pointer tracking which Scan Image is currently displayed.
- **Slideshow Mode**: A state in which the Medical_Viewer automatically advances to the next Scan Image at a fixed interval.
- **Zoom Mode**: A state in which the Medical_Viewer displays the current Scan Image at an enlarged scale.
- **Fine Zoom**: A continuous zoom mode in which the zoom scale is dynamically adjusted based on the measured distance between the thumb tip and index finger tip landmarks, rather than toggling between fixed zoom levels.
- **Stability Filter**: A mechanism that requires a gesture to be consistently detected for a minimum number of consecutive frames before it is forwarded to the Action_Dispatcher.
- **Debounce**: The existing mechanism in the Action_Dispatcher that prevents the same action from firing more than once within a 1.5-second cooldown window.
- **Swipe Cooldown**: A separate cooldown timer applied exclusively to swipe gestures to prevent rapid unintended navigation.
- **Meta-Gesture**: A gesture that, when held for a required duration (measured in frames or seconds), triggers a context switch rather than a standard action.
- **Gesture Duration Tracker**: A per-gesture frame counter maintained by the Gesture_Engine that increments each frame a specific gesture is continuously detected and resets when the gesture changes.
- **Continuous Gesture**: A gesture whose effect is applied dynamically on every frame it is detected, rather than triggering a single discrete action on confirmation.
- **Fail-Safe**: A mechanism that allows the user to cancel an in-progress gesture or pause the entire system using a dedicated gesture combination.
- **UI_Overlay**: On-screen text and graphical elements rendered on the live camera feed using OpenCV.
- **Patient Metadata**: Contextual information displayed in the UI_Overlay, including a patient identifier and the current image index within the Scan Series.
- **Landmark**: A 3D coordinate point on the hand skeleton as produced by MediaPipe (e.g., wrist = landmark 0).
- **dx**: The horizontal displacement of the wrist Landmark between the oldest and newest entries in the position buffer.
- **dy**: The vertical displacement of the wrist Landmark between the oldest and newest entries in the position buffer.
- **dz**: The depth displacement of the wrist Landmark between the oldest and newest entries in the position buffer.
- **push_forward**: A dynamic gesture detected when the wrist dz value drops below a negative threshold, indicating the hand is moving toward the camera.
- **pull_back**: A dynamic gesture detected when the wrist dz value exceeds a positive threshold, indicating the hand is moving away from the camera.
- **swipe_up**: A dynamic gesture detected when dy is below a negative threshold, indicating an upward wrist movement.
- **swipe_down**: A dynamic gesture detected when dy exceeds a positive threshold, indicating a downward wrist movement.
- **peace_sign**: A static gesture (index and middle fingers extended, others curled) used as a Meta-Gesture to switch to the `media_player` context.
- **ok_sign**: A static gesture (thumb and index finger forming a circle, other fingers extended) used to confirm a selection in the `medical_viewer` context.
- **pinch**: A static gesture (thumb and index finger brought close together) used to activate Fine Zoom in the `medical_viewer` context.
- **three_fingers**: A static gesture (index, middle, and ring fingers extended) used as a Meta-Gesture to switch to the `medical_viewer` context.
- **four_fingers**: A static gesture (index, middle, ring, and pinky fingers extended) used as an extended gesture in the system.

---

## Requirements

### Requirement 1: Medical Viewer Context Registration

**User Story:** As a developer, I want a `medical_viewer` context registered in the Action_Dispatcher, so that gesture-to-action mappings specific to medical image navigation are available at runtime.

#### Acceptance Criteria

1. THE Action_Dispatcher SHALL include `"medical_viewer"` as a valid entry in `CONTEXT_MAP`.
2. WHEN `set_context("medical_viewer")` is called, THE Action_Dispatcher SHALL set the active Context to `"medical_viewer"` and print a confirmation message.
3. IF `set_context` is called with a name not present in `CONTEXT_MAP`, THEN THE Action_Dispatcher SHALL print an error message and leave the active Context unchanged.
4. THE Action_Dispatcher SHALL accept `"medical_viewer"` as a valid value for the `--context` command-line argument in `main.py`.

---

### Requirement 2: Gesture-Based Context Switching via Meta-Gestures

**User Story:** As a doctor, I want to switch between operational contexts using hand gestures held for a defined duration, so that I can activate the appropriate control mode without touching any input device.

#### Acceptance Criteria

1. THE Gesture_Engine SHALL maintain a Gesture Duration Tracker (frame counter) for each gesture that increments each frame the gesture is continuously detected and resets to zero when the detected gesture changes.
2. WHEN the `three_fingers` gesture is continuously detected for 30 or more consecutive frames, THE System SHALL call `set_context("medical_viewer")` and reset the Gesture Duration Tracker for `three_fingers`.
3. WHEN the `peace_sign` gesture is continuously detected for 30 or more consecutive frames, THE System SHALL call `set_context("media_player")` and reset the Gesture Duration Tracker for `peace_sign`.
4. WHEN the `open_palm` gesture is continuously detected for 2 seconds (approximately 60 frames at 30 fps), THE System SHALL call `set_context("default")` and reset the Gesture Duration Tracker for `open_palm`.
5. THE System SHALL enforce a 3-second cooldown between any two context switch events, during which Meta-Gesture triggers SHALL be ignored.
6. WHILE a Meta-Gesture is being held and has not yet reached its required duration, THE UI_Overlay SHALL display a progress indicator showing the hold percentage (e.g., `"Switching to Medical Mode... (70%)"`).
7. WHEN a context switch is triggered via Meta-Gesture, THE UI_Overlay SHALL reflect the updated Context name within the same rendered frame.

---

### Requirement 3: Gesture-to-Action Mapping for Medical Viewer

**User Story:** As a doctor, I want specific hand gestures to trigger medical image navigation and control actions, so that I can operate the scan viewer entirely without touching any surface.

#### Acceptance Criteria

1. WHEN the `"medical_viewer"` Context is active and the gesture `"swipe_right"` is recognized, THE Action_Dispatcher SHALL call `Medical_Viewer.next_image()`.
2. WHEN the `"medical_viewer"` Context is active and the gesture `"swipe_left"` is recognized, THE Action_Dispatcher SHALL call `Medical_Viewer.prev_image()`.
3. WHEN the `"medical_viewer"` Context is active and the gesture `"swipe_up"` is recognized, THE Action_Dispatcher SHALL call `Medical_Viewer.jump_forward(5)`.
4. WHEN the `"medical_viewer"` Context is active and the gesture `"swipe_down"` is recognized, THE Action_Dispatcher SHALL call `Medical_Viewer.jump_backward(5)`.
5. WHEN the `"medical_viewer"` Context is active and the gesture `"open_palm"` is recognized as a discrete action (not held as a Meta-Gesture), THE Action_Dispatcher SHALL call `Medical_Viewer.toggle_slideshow()`.
6. WHEN the `"medical_viewer"` Context is active and the gesture `"closed_fist"` is recognized, THE Action_Dispatcher SHALL call `Medical_Viewer.zoom_toggle()`.
7. WHEN the `"medical_viewer"` Context is active and the gesture `"pinch"` is recognized, THE Action_Dispatcher SHALL activate Fine Zoom mode and continuously update the zoom scale based on the thumb-index distance on each subsequent frame.
8. WHEN the `"medical_viewer"` Context is active and the gesture `"thumbs_up"` is recognized, THE Action_Dispatcher SHALL call `Medical_Viewer.mark_image()`.
9. WHEN the `"medical_viewer"` Context is active and the gesture `"ok_sign"` is recognized, THE Action_Dispatcher SHALL call `Medical_Viewer.confirm_selection()`.
10. WHEN the `"medical_viewer"` Context is active and the gesture `"peace_sign"` is recognized as a discrete action (not held as a Meta-Gesture), THE Action_Dispatcher SHALL call `Medical_Viewer.exit_zoom_mode()`.
11. WHEN the `"medical_viewer"` Context is active and the gesture `"push_forward"` is recognized, THE Action_Dispatcher SHALL call `Medical_Viewer.select_activate()`.
12. WHEN the `"medical_viewer"` Context is active and the gesture `"pull_back"` is recognized, THE Action_Dispatcher SHALL call `Medical_Viewer.go_back()`.
13. THE Action_Dispatcher SHALL apply the existing 1.5-second Debounce to all discrete gesture actions in the `"medical_viewer"` Context.

---

### Requirement 4: Medical Viewer Module — Image Loading

**User Story:** As a doctor, I want the system to load all scan images from a directory automatically, so that I can navigate through a complete scan series without manual file selection.

#### Acceptance Criteria

1. THE Medical_Viewer SHALL expose a `load_images(directory: str)` function that reads all image files with extensions `.jpg`, `.jpeg`, and `.png` from the specified directory in case-insensitive alphabetical order.
2. WHEN `load_images()` is called with a valid directory path, THE Medical_Viewer SHALL populate the internal Scan Series and set the Current Index to `0`.
3. IF `load_images()` is called with a directory path that does not exist, THEN THE Medical_Viewer SHALL raise a `FileNotFoundError` with a descriptive message.
4. IF `load_images()` is called with a directory that contains no supported image files, THEN THE Medical_Viewer SHALL raise a `ValueError` with a descriptive message.
5. THE Medical_Viewer SHALL retain the loaded Scan Series in memory for the duration of the session without reloading from disk on each navigation action.

---

### Requirement 5: Medical Viewer Module — Image Display

**User Story:** As a doctor, I want the current scan image to be displayed in an OpenCV window with patient metadata, so that I can view the relevant clinical information alongside the image.

#### Acceptance Criteria

1. THE Medical_Viewer SHALL expose a `show_image()` function that renders the Scan Image at the Current Index in a dedicated OpenCV window named `"Medical Viewer"`.
2. WHEN `show_image()` is called, THE Medical_Viewer SHALL overlay the text `"Patient ID: <id>"` in the top-left region of the displayed image.
3. WHEN `show_image()` is called, THE Medical_Viewer SHALL overlay the text `"Scan: <current>/<total>"` (e.g., `"Scan: 3/10"`) in the top-left region of the displayed image, below the patient ID.
4. WHILE Zoom Mode is active, THE Medical_Viewer SHALL display the current Scan Image scaled to 2× its original dimensions.
5. WHILE Fine Zoom mode is active, THE Medical_Viewer SHALL display the current Scan Image scaled continuously based on the current thumb-index distance, with a minimum scale of 1.0× and a maximum scale of 4.0×.
6. WHILE neither Zoom Mode nor Fine Zoom mode is active, THE Medical_Viewer SHALL display the current Scan Image at its original dimensions.

---

### Requirement 6: Medical Viewer Module — Navigation

**User Story:** As a doctor, I want to navigate forward, backward, and by larger increments through scan images using gestures, so that I can review each frame of a scan series efficiently.

#### Acceptance Criteria

1. WHEN `next_image()` is called and the Current Index is less than the last index of the Scan Series, THE Medical_Viewer SHALL increment the Current Index by 1 and call `show_image()`.
2. WHEN `next_image()` is called and the Current Index equals the last index of the Scan Series, THE Medical_Viewer SHALL wrap the Current Index to `0` and call `show_image()`.
3. WHEN `prev_image()` is called and the Current Index is greater than `0`, THE Medical_Viewer SHALL decrement the Current Index by 1 and call `show_image()`.
4. WHEN `prev_image()` is called and the Current Index equals `0`, THE Medical_Viewer SHALL wrap the Current Index to the last index of the Scan Series and call `show_image()`.
5. WHEN `jump_forward(n)` is called, THE Medical_Viewer SHALL advance the Current Index by `n` positions, wrapping to the beginning of the Scan Series if the result exceeds the last index, and call `show_image()`.
6. WHEN `jump_backward(n)` is called, THE Medical_Viewer SHALL decrement the Current Index by `n` positions, wrapping to the end of the Scan Series if the result is below `0`, and call `show_image()`.

---

### Requirement 7: Medical Viewer Module — Slideshow Mode

**User Story:** As a doctor, I want to toggle an automatic slideshow that advances images at a fixed interval, so that I can review a scan series hands-free.

#### Acceptance Criteria

1. THE Medical_Viewer SHALL expose a `toggle_slideshow()` function that alternates Slideshow Mode between active and inactive states.
2. WHILE Slideshow Mode is active, THE Medical_Viewer SHALL automatically call `next_image()` at an interval of 2 seconds.
3. WHEN `toggle_slideshow()` is called while Slideshow Mode is active, THE Medical_Viewer SHALL deactivate Slideshow Mode and stop automatic advancement.
4. WHEN `toggle_slideshow()` is called while Slideshow Mode is inactive, THE Medical_Viewer SHALL activate Slideshow Mode and begin automatic advancement.

---

### Requirement 8: Medical Viewer Module — Zoom Mode

**User Story:** As a doctor, I want to toggle a discrete zoom mode on the current scan image, so that I can examine fine anatomical details without navigating away.

#### Acceptance Criteria

1. THE Medical_Viewer SHALL expose a `zoom_toggle()` function that alternates Zoom Mode between active and inactive states.
2. WHEN `zoom_toggle()` is called while Zoom Mode is inactive, THE Medical_Viewer SHALL activate Zoom Mode and re-render the current Scan Image at 2× scale.
3. WHEN `zoom_toggle()` is called while Zoom Mode is active, THE Medical_Viewer SHALL deactivate Zoom Mode and re-render the current Scan Image at its original scale.
4. THE Medical_Viewer SHALL expose an `exit_zoom_mode()` function that deactivates both Zoom Mode and Fine Zoom mode and re-renders the current Scan Image at its original scale.

---

### Requirement 9: Medical Viewer Module — Image Marking

**User Story:** As a doctor, I want to mark a scan image of interest using a gesture, so that I can flag specific frames for later review.

#### Acceptance Criteria

1. THE Medical_Viewer SHALL expose a `mark_image()` function that adds the Current Index to an internal set of marked image indices.
2. WHEN `mark_image()` is called for an index already in the marked set, THE Medical_Viewer SHALL leave the marked set unchanged (idempotent operation).
3. WHEN `show_image()` is called for a Scan Image whose index is in the marked set, THE Medical_Viewer SHALL render a visible indicator (e.g., a colored border or overlay text `"MARKED"`) on the displayed image.

---

### Requirement 10: Enhanced Swipe and Dynamic Gesture Detection

**User Story:** As a doctor, I want swipe and depth-based gestures to be reliably detected from wrist motion, so that I can navigate images and trigger actions without relying on the ML classifier for motion-based inputs.

#### Acceptance Criteria

1. THE Gesture_Engine SHALL track the wrist Landmark (landmark index 0) x, y, and z coordinates across the last N frames using a position buffer, where N is configurable and defaults to 10.
2. WHEN the absolute value of dx exceeds a configurable threshold (default 0.15) AND the absolute value of dy is below a configurable threshold (default 0.10), THE Gesture_Engine SHALL classify the motion as `"swipe_right"` if dx is positive or `"swipe_left"` if dx is negative.
3. WHEN dy is below a configurable negative threshold (default −0.12) AND the absolute value of dx is below the horizontal threshold, THE Gesture_Engine SHALL classify the motion as `"swipe_up"`.
4. WHEN dy exceeds a configurable positive threshold (default 0.12) AND the absolute value of dx is below the horizontal threshold, THE Gesture_Engine SHALL classify the motion as `"swipe_down"`.
5. WHEN dz is below a configurable negative threshold (default −0.10), THE Gesture_Engine SHALL classify the motion as `"push_forward"`.
6. WHEN dz exceeds a configurable positive threshold (default 0.10), THE Gesture_Engine SHALL classify the motion as `"pull_back"`.
7. IF no motion threshold is exceeded, THEN THE Gesture_Engine SHALL not emit a dynamic gesture and SHALL proceed to static ML classification.
8. THE Action_Dispatcher SHALL maintain a separate dynamic gesture cooldown timer of 1.0 seconds applied to all dynamic gestures (`swipe_right`, `swipe_left`, `swipe_up`, `swipe_down`, `push_forward`, `pull_back`) in the `"medical_viewer"` Context, independent of the general Debounce timer.

---

### Requirement 11: Gesture Stability Filter and Confidence Threshold

**User Story:** As a doctor, I want the system to confirm a gesture is stable and high-confidence before executing an action, so that brief, accidental, or uncertain hand positions do not trigger unintended commands.

#### Acceptance Criteria

1. THE Gesture_Engine SHALL maintain a prediction buffer of size 7 (increased from 5) using a rolling window over the most recent ML classification results.
2. THE Gesture_Engine SHALL maintain a stability counter that increments each frame a gesture label remains unchanged and resets to zero when the label changes.
3. WHEN the stability counter reaches a value between 3 and 5 consecutive frames with the same gesture label, THE Gesture_Engine SHALL mark the gesture as stable and forward it to the Action_Dispatcher.
4. THE Gesture_Engine SHALL apply a confidence threshold of 0.80 to all ML classifier predictions; WHEN the maximum class probability is below 0.80, THE Gesture_Engine SHALL classify the gesture as `"Unknown"` and SHALL NOT forward it to the Action_Dispatcher.
5. WHILE the stability counter is between 1 and the required stable frame count (exclusive), THE UI_Overlay SHALL display the text `"Gesture Detected..."` to indicate a pending gesture.
6. WHEN the gesture label changes before the stability counter reaches the required stable frame count, THE Gesture_Engine SHALL reset the stability counter and clear the `"Gesture Detected..."` indicator.

---

### Requirement 12: Enhanced UI Overlay for Medical Viewer

**User Story:** As a doctor, I want a clear on-screen overlay showing the current gesture, gesture confidence, triggered action, active context, patient metadata, and gesture hold progress, so that I have full situational awareness during a scan review session.

#### Acceptance Criteria

1. WHILE the `"medical_viewer"` Context is active, THE UI_Overlay SHALL display the current gesture label in the top-left region of the camera feed frame.
2. WHILE the `"medical_viewer"` Context is active, THE UI_Overlay SHALL display the gesture confidence as a percentage (e.g., `"Confidence: 87%"`) below the gesture label.
3. WHILE the `"medical_viewer"` Context is active, THE UI_Overlay SHALL display the most recently triggered action name below the confidence indicator.
4. WHILE the `"medical_viewer"` Context is active, THE UI_Overlay SHALL display the text `"Context: MEDICAL VIEWER"` in the top-left region of the camera feed frame.
5. WHILE the `"medical_viewer"` Context is active, THE UI_Overlay SHALL display the current Patient ID and image index (e.g., `"Patient ID: P1234 | Scan: 3/10"`) in the top-left region of the camera feed frame.
6. WHILE a Meta-Gesture is being held and has not yet triggered a context switch, THE UI_Overlay SHALL display a hold progress indicator (e.g., `"Switching to Medical Mode... (70%)"`) showing the percentage of the required hold duration completed.
7. THE UI_Overlay SHALL render all text using `cv2.putText()` with font size and color sufficient for readability against a dark background.
8. WHERE a hand is detected in the frame, THE UI_Overlay SHALL render a bounding box around the detected hand region.

---

### Requirement 13: Extended Static Gesture Set — Data Collection

**User Story:** As a developer, I want to collect training samples for five new static gestures using the existing data collection tool, so that the ML model can be retrained to recognize the extended gesture vocabulary.

#### Acceptance Criteria

1. THE `collect_data.py` script SHALL map the following keyboard keys to the corresponding new gesture labels: `7` → `"peace_sign"`, `8` → `"ok_sign"`, `9` → `"pinch"`, `0` → `"three_fingers"`, `q` → `"four_fingers"`.
2. THE `collect_data.py` script SHALL retain all existing key mappings (`1` through `6`) unchanged.
3. WHEN a new gesture key is pressed during a data collection session, THE `collect_data.py` script SHALL record normalized landmark samples for that gesture label to `gesture_dataset.csv` using the same normalization and CSV format as existing gestures.
4. THE `gesture_dataset.csv` file SHALL contain a minimum of 300 samples per new gesture label (`peace_sign`, `ok_sign`, `pinch`, `three_fingers`, `four_fingers`) before the model retraining step is executed.
5. WHILE a gesture key is held and samples are being recorded, THE `collect_data.py` script SHALL display the active label on the camera feed frame (e.g., `"Label: peace_sign"`).

---

### Requirement 14: Extended Static Gesture Set — Model Retraining

**User Story:** As a developer, I want to retrain the Random Forest classifier with the extended gesture dataset, so that the deployed model recognizes all new gestures with sufficient accuracy.

#### Acceptance Criteria

1. WHEN `train_model.py` is executed after the extended dataset is available, THE `train_model.py` script SHALL load `gesture_dataset.csv`, encode all gesture labels including the five new gestures, and train a Random Forest classifier using the existing training configuration.
2. WHEN training is complete, THE `train_model.py` script SHALL save the updated model to `models/gesture_classifier.pkl` and the updated label encoder to `models/label_encoder.pkl`, overwriting the previous versions.
3. THE trained model SHALL achieve a classification accuracy of at least 90% on the held-out test set (20% of the dataset) across all gesture classes including the five new gestures.
4. WHEN training is complete, THE `train_model.py` script SHALL print a classification report that includes per-class precision, recall, and F1-score for all gesture labels.
5. THE `train_model.py` script SHALL use stratified train-test splitting to ensure all gesture classes are proportionally represented in both the training and test sets.

---

### Requirement 15: Continuous Gesture Control — Fine Zoom

**User Story:** As a doctor, I want to control the zoom level continuously by adjusting the distance between my thumb and index finger, so that I can smoothly scale a scan image to the desired magnification.

#### Acceptance Criteria

1. WHILE the `"pinch"` gesture is the active stable gesture in the `"medical_viewer"` Context, THE Gesture_Engine SHALL measure the Euclidean distance between the thumb tip (landmark 4) and index finger tip (landmark 8) on every frame.
2. THE Gesture_Engine SHALL map the thumb-index distance to a zoom scale value, where the minimum measurable distance corresponds to a scale of 1.0× and the maximum measurable distance corresponds to a scale of 4.0×.
3. WHILE Fine Zoom mode is active, THE Medical_Viewer SHALL re-render the current Scan Image at the updated zoom scale on every frame without requiring a discrete gesture confirmation.
4. WHEN the `"pinch"` gesture is no longer detected (gesture changes), THE Gesture_Engine SHALL deactivate Fine Zoom mode and THE Medical_Viewer SHALL retain the last applied zoom scale until explicitly reset.
5. WHILE Fine Zoom mode is active, THE UI_Overlay SHALL display the current zoom scale value (e.g., `"Zoom: 2.3×"`).

---

### Requirement 16: Continuous Gesture Control — Brightness

**User Story:** As a doctor, I want to control image brightness continuously by moving my open palm vertically, so that I can adjust scan image visibility without leaving the gesture control mode.

#### Acceptance Criteria

1. WHILE the `"open_palm"` gesture is the active stable gesture in the `"medical_viewer"` Context and vertical wrist movement is detected, THE Gesture_Engine SHALL treat the gesture as a Continuous Gesture for brightness control rather than triggering `toggle_slideshow()`.
2. THE Gesture_Engine SHALL map upward wrist movement (negative dy per frame) to an increase in brightness and downward wrist movement (positive dy per frame) to a decrease in brightness, with a configurable sensitivity factor.
3. THE Medical_Viewer SHALL apply the brightness adjustment to the displayed Scan Image on every frame that the Continuous Gesture is active.
4. THE Medical_Viewer SHALL clamp the brightness value within a range of 0 (minimum) to 255 (maximum) and SHALL NOT apply adjustments that would exceed these bounds.
5. WHILE brightness control via Continuous Gesture is active, THE UI_Overlay SHALL display the current brightness value (e.g., `"Brightness: 142"`).

---

### Requirement 17: Fail-Safe Mechanism

**User Story:** As a doctor, I want a reliable way to cancel an in-progress gesture or pause the entire gesture control system, so that I can safely interrupt unintended actions in a clinical setting.

#### Acceptance Criteria

1. WHEN the `"open_palm"` gesture is detected simultaneously with a lateral shake motion (dx alternating sign across at least 3 consecutive position buffer samples), THE System SHALL cancel any in-progress gesture, reset the Gesture Duration Tracker for all gestures, and discard any pending action.
2. WHEN the `"closed_fist"` gesture is continuously detected for 2 seconds (approximately 60 frames at 30 fps), THE System SHALL enter a paused state in which gesture recognition output is suppressed and no actions are dispatched.
3. WHILE the System is in the paused state, THE UI_Overlay SHALL display the text `"SYSTEM PAUSED"` prominently on the camera feed frame.
4. WHEN the `"open_palm"` gesture is detected while the System is in the paused state, THE System SHALL exit the paused state and resume normal gesture recognition and action dispatch.
5. WHEN the fail-safe cancel is triggered, THE UI_Overlay SHALL display the text `"Gesture Cancelled"` for a minimum of 1 second before clearing.

---

### Requirement 18: Optional Web Dashboard

**User Story:** As a clinical supervisor, I want a web-based dashboard that shows live gesture data and action logs, so that I can monitor the system's activity without being at the workstation.

#### Acceptance Criteria

1. WHERE the Dashboard is enabled, THE Dashboard SHALL expose an HTTP endpoint at `/status` that returns a JSON object containing the current gesture label, the most recently triggered action, and the Current Index.
2. WHERE the Dashboard is enabled, THE Dashboard SHALL expose an HTTP endpoint at `/logs` that returns the last 50 entries from the action log as a JSON array.
3. WHERE the Dashboard is enabled, THE Dashboard SHALL serve an HTML frontend at `/` that displays the live gesture, current action, and image index, refreshing at an interval of no more than 2 seconds.
4. WHERE the Dashboard is enabled and WebSocket support is configured, THE Dashboard SHALL push updates to connected clients within 500 milliseconds of a state change, as an alternative to polling.
5. IF the Dashboard server fails to bind to its configured port, THEN THE Dashboard SHALL log the error and exit with a non-zero status code.
