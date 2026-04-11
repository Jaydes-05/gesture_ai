"""
Import External Gesture Data
=============================
Processes a folder of gesture images through MediaPipe, extracts normalized
hand landmarks, and appends them to data/gesture_dataset.csv.

FOLDER STRUCTURE EXPECTED:
    external_data/
        open_palm/
            img001.jpg
            img002.png
            ...
        closed_fist/
            img001.jpg
            ...
        thumbs_up/
            ...
        (any gesture label name as subfolder)

USAGE:
    python import_external_data.py
    python import_external_data.py --input external_data --output data/gesture_dataset.csv
    python import_external_data.py --input external_data --dry-run

NOTES:
    - Only images where MediaPipe detects exactly one hand are used.
    - Landmarks are normalized the same way as collect_data.py (wrist subtraction).
    - Subfolder names become the gesture label — must match your existing labels
      or be new labels you want to add.
    - Use --dry-run to preview counts without writing anything.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np

# ====== VALID GESTURE LABELS ======
# These are the labels the model currently knows.
# Subfolders with other names will be imported as NEW labels (and require retraining).
KNOWN_LABELS = {
    "open_palm", "closed_fist", "thumbs_up", "swipe_left", "swipe_right",
    "point_up", "peace_sign", "ok_sign", "pinch", "three_fingers", "four_fingers",
}

SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}

# ====== MEDIAPIPE SETUP ======
mp_hands = mp.solutions.hands


# ====== NORMALIZATION (same as collect_data.py) ======
def normalize_landmarks(landmarks: np.ndarray) -> np.ndarray:
    """Subtract wrist position (landmark 0) from all landmarks."""
    wrist = landmarks[0:3]
    normalized = landmarks - np.tile(wrist, 21)
    return normalized


# ====== PROCESS A SINGLE IMAGE ======
def process_image(image_path: Path, hands_detector) -> list[float] | None:
    """
    Run MediaPipe on one image and return normalized landmark features,
    or None if no hand (or multiple hands) detected.
    """
    image = cv2.imread(str(image_path))
    if image is None:
        return None

    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    result = hands_detector.process(rgb)

    if not result.multi_hand_landmarks:
        return None

    if len(result.multi_hand_landmarks) != 1:
        # Skip images with multiple hands to keep data clean
        return None

    hand_landmarks = result.multi_hand_landmarks[0]

    raw = []
    for lm in hand_landmarks.landmark:
        raw.extend([lm.x, lm.y, lm.z])

    raw_array = np.array(raw)
    normalized = normalize_landmarks(raw_array)
    return normalized.tolist()


# ====== MAIN ======
def main():
    parser = argparse.ArgumentParser(
        description="Import external gesture images into gesture_dataset.csv"
    )
    parser.add_argument(
        "--input",
        type=str,
        default="external_data",
        help="Root folder containing gesture subfolders (default: external_data/)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="data/gesture_dataset.csv",
        help="CSV file to append to (default: data/gesture_dataset.csv)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview counts without writing to CSV",
    )
    parser.add_argument(
        "--static-image-mode",
        action="store_true",
        default=True,
        help="Use MediaPipe static image mode (recommended for photos, default: True)",
    )
    args = parser.parse_args()

    input_root = Path(args.input)
    output_path = Path(args.output)

    if not input_root.exists():
        print(f"❌ Input folder not found: {input_root}")
        print(f"   Create it and add gesture subfolders inside.")
        sys.exit(1)

    # Discover gesture subfolders
    gesture_dirs = sorted([d for d in input_root.iterdir() if d.is_dir()])
    if not gesture_dirs:
        print(f"❌ No subfolders found in {input_root}")
        print(f"   Expected structure: {input_root}/open_palm/, {input_root}/thumbs_up/, ...")
        sys.exit(1)

    print(f"\n📂 Input folder : {input_root.resolve()}")
    print(f"📄 Output CSV   : {output_path.resolve()}")
    print(f"🔍 Found gesture folders: {[d.name for d in gesture_dirs]}\n")

    # Warn about unknown labels
    for d in gesture_dirs:
        if d.name not in KNOWN_LABELS:
            print(f"⚠️  '{d.name}' is a NEW label not in the current model — "
                  f"you'll need to retrain after importing.")

    # Check output CSV exists and has correct header
    header = [f"{axis}{i}" for i in range(21) for axis in ["x", "y", "z"]]
    header.append("label")

    if not output_path.exists():
        print(f"📝 Output CSV not found — will create it with header.")
        if not args.dry_run:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", newline="") as f:
                csv.writer(f).writerow(header)

    # Process images
    total_written = 0
    total_skipped = 0
    summary: dict[str, dict] = {}

    with mp_hands.Hands(
        static_image_mode=True,
        max_num_hands=1,
        min_detection_confidence=0.5,
    ) as hands_detector:

        for gesture_dir in gesture_dirs:
            label = gesture_dir.name
            image_files = [
                f for f in gesture_dir.iterdir()
                if f.is_file() and f.suffix.lower() in SUPPORTED_EXTENSIONS
            ]

            written = 0
            skipped = 0
            rows_to_write: list[list] = []

            for img_path in image_files:
                features = process_image(img_path, hands_detector)
                if features is None:
                    skipped += 1
                    continue
                row = features + [label]
                rows_to_write.append(row)
                written += 1

            summary[label] = {
                "total_images": len(image_files),
                "written": written,
                "skipped": skipped,
            }

            if not args.dry_run and rows_to_write:
                with open(output_path, "a", newline="") as f:
                    writer = csv.writer(f)
                    for row in rows_to_write:
                        writer.writerow(row)

            total_written += written
            total_skipped += skipped

    # Print summary
    print("=" * 55)
    print(f"{'Gesture':<20} {'Images':<10} {'Imported':<10} {'Skipped'}")
    print("-" * 55)
    for label, stats in summary.items():
        marker = "✅" if stats["written"] > 0 else "⚠️ "
        print(f"{marker} {label:<18} {stats['total_images']:<10} "
              f"{stats['written']:<10} {stats['skipped']}")
    print("=" * 55)
    print(f"Total imported : {total_written}")
    print(f"Total skipped  : {total_skipped} "
          f"(no hand detected or multiple hands)")

    if args.dry_run:
        print("\n🔍 DRY RUN — nothing was written to CSV.")
    else:
        print(f"\n✅ Done! {total_written} rows appended to {output_path}")
        print(f"   Run  python train_model.py  to retrain with the new data.")


if __name__ == "__main__":
    main()
