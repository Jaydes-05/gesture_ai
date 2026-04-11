import cv2
import mediapipe as mp
import numpy as np
import csv
from pathlib import Path

# ====== Setup Paths ======
DATA_PATH = Path("data/gesture_dataset.csv")
DATA_PATH.parent.mkdir(exist_ok=True)

# ====== MediaPipe Setup ======
mp_hands = mp.solutions.hands
hands = mp_hands.Hands(max_num_hands=1)
mp_draw = mp.solutions.drawing_utils

# ====== Label Mapping ======
labels = {
    ord('1'): "open_palm",
    ord('2'): "closed_fist",
    ord('3'): "thumbs_up",
    ord('4'): "swipe_left",
    ord('5'): "swipe_right",
    ord('6'): "point_up",
    # New gestures for extended gesture set
    ord('7'): "peace_sign",
    ord('8'): "ok_sign",
    ord('9'): "pinch",
    ord('0'): "three_fingers",
    ord('q'): "four_fingers",
}

current_label = None

# ====== Open Camera ======
cap = cv2.VideoCapture(0)

# ====== CSV Setup ======
file_exists = DATA_PATH.exists()

with open(DATA_PATH, mode='a', newline='') as f:
    writer = csv.writer(f)

    if not file_exists:
        header = [f"{axis}{i}" for i in range(21) for axis in ['x', 'y', 'z']]
        header.append("label")
        writer.writerow(header)

    print("Press keys 1-6 (existing) or 7-9, 0 (new gestures) to select gesture.")
    print("  1=open_palm  2=closed_fist  3=thumbs_up  4=swipe_left  5=swipe_right  6=point_up")
    print("  7=peace_sign  8=ok_sign  9=pinch  0=three_fingers  q=four_fingers")
    print("Press 'q' to quit (when no gesture is active) or select four_fingers first.")
    print("NOTE: 'q' maps to four_fingers. Use Ctrl+C or close the window to quit.")

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        # Flip for mirror view
        frame = cv2.flip(frame, 1)

        # Convert to RGB
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        # Detect hands
        result = hands.process(rgb)

        if result.multi_hand_landmarks:
            for hand_landmarks in result.multi_hand_landmarks:

                # Draw landmarks
                mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)

                # Extract landmarks
                landmarks = []
                for lm in hand_landmarks.landmark:
                    landmarks.extend([lm.x, lm.y, lm.z])

                # Convert to numpy
                landmarks = np.array(landmarks)

                # ===== NORMALIZATION =====
                wrist = landmarks[0:3]  # first point (x,y,z)
                normalized = landmarks - np.tile(wrist, 21)

                # ===== SAVE DATA =====
                if current_label is not None:
                    row = normalized.tolist()
                    row.append(current_label)
                    writer.writerow(row)

                # Show current label
                cv2.putText(frame, f"Label: {current_label}", (10, 40),
                            cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 2)

        # Show frame
        cv2.imshow("Data Collection", frame)

        # Key controls
        key = cv2.waitKey(1) & 0xFF

        if key in labels:
            current_label = labels[key]
            print(f"Recording: {current_label}")

        elif key == 27:  # Escape key to quit
            break

# Cleanup
cap.release()
cv2.destroyAllWindows()