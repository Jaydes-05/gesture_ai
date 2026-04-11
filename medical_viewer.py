"""
Medical Image Viewer module for gesture-controlled scan navigation.

Provides the MedicalViewer class for loading, displaying, and navigating
MRI/CT scan image series in a sterile clinical environment.
"""

from __future__ import annotations

import time
from pathlib import Path

import cv2
import numpy as np


class MedicalViewer:
    """Touchless medical image viewer driven by hand-gesture commands."""

    SLIDESHOW_INTERVAL: float = 2.0  # seconds between auto-advances

    def __init__(self) -> None:
        self.scan_series: list[str] = []
        self.current_index: int = 0
        self.zoom_active: bool = False
        self.fine_zoom_active: bool = False
        self.zoom_scale: float = 1.0
        self.slideshow_active: bool = False
        self.slideshow_last_time: float = 0.0
        self.marked_images: set[int] = set()
        self.brightness_offset: float = 0.0
        self.patient_id: str = "P1234"

    # ------------------------------------------------------------------
    # Image loading
    # ------------------------------------------------------------------

    def load_images(self, directory: str) -> None:
        """Load all supported image files from *directory* into scan_series.

        Supported extensions: .jpg, .jpeg, .png (case-insensitive).
        Files are sorted in case-insensitive alphabetical order.
        current_index is reset to 0 after loading.

        Raises:
            FileNotFoundError: If *directory* does not exist on the filesystem.
            ValueError: If *directory* exists but contains no supported images.
        """
        path = Path(directory)

        if not path.exists():
            raise FileNotFoundError(f"Directory not found: {directory}")

        supported_suffixes = {".jpg", ".jpeg", ".png"}
        image_files = [
            f for f in path.iterdir()
            if f.is_file() and f.suffix.lower() in supported_suffixes
        ]

        if not image_files:
            raise ValueError(f"No supported image files found in: {directory}")

        # Sort case-insensitively by filename
        image_files.sort(key=lambda f: f.name.lower())

        self.scan_series = [str(f) for f in image_files]
        self.current_index = 0

    # ------------------------------------------------------------------
    # Display
    # ------------------------------------------------------------------

    def show_image(self) -> None:
        """Render the current scan image in the 'Medical Viewer' OpenCV window."""
        if not self.scan_series:
            return

        image = cv2.imread(self.scan_series[self.current_index])
        if image is None:
            print(f"Warning: could not read image {self.scan_series[self.current_index]}")
            return

        image = self.apply_brightness(image)

        # Apply zoom
        if self.fine_zoom_active or self.zoom_active:
            scale = self.zoom_scale if (self.fine_zoom_active or self.zoom_active) else 1.0
            h, w = image.shape[:2]
            new_w, new_h = int(w * scale), int(h * scale)
            image = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_LINEAR)

        total = len(self.scan_series)
        cv2.putText(
            image,
            f"Patient ID: {self.patient_id}",
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2,
        )
        cv2.putText(
            image,
            f"Scan: {self.current_index + 1}/{total}",
            (10, 60),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (255, 255, 255),
            2,
        )

        if self.current_index in self.marked_images:
            cv2.putText(
                image,
                "MARKED",
                (10, 90),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9,
                (0, 0, 255),
                2,
            )

        cv2.imshow("Medical Viewer", image)

        # Push scan frame to dashboard
        try:
            from dashboard.server import set_scan_frame
            set_scan_frame(image)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------

    def next_image(self) -> None:
        """Advance to the next image, wrapping around at the end."""
        if not self.scan_series:
            return
        self.current_index = (self.current_index + 1) % len(self.scan_series)
        self.show_image()

    def prev_image(self) -> None:
        """Go back to the previous image, wrapping around at the start."""
        if not self.scan_series:
            return
        self.current_index = (self.current_index - 1) % len(self.scan_series)
        self.show_image()

    def jump_forward(self, n: int) -> None:
        """Advance by *n* images with wrap-around."""
        if not self.scan_series:
            return
        self.current_index = (self.current_index + n) % len(self.scan_series)
        self.show_image()

    def jump_backward(self, n: int) -> None:
        """Go back by *n* images with wrap-around."""
        if not self.scan_series:
            return
        self.current_index = (self.current_index - n) % len(self.scan_series)
        self.show_image()

    # ------------------------------------------------------------------
    # Slideshow
    # ------------------------------------------------------------------

    def toggle_slideshow(self) -> None:
        """Toggle automatic slideshow mode on/off."""
        self.slideshow_active = not self.slideshow_active
        if self.slideshow_active:
            self.slideshow_last_time = time.time()

    def update(self) -> None:
        """Called every frame from the main loop; handles the slideshow timer."""
        if self.slideshow_active and self.scan_series:
            now = time.time()
            if now - self.slideshow_last_time >= self.SLIDESHOW_INTERVAL:
                self.next_image()
                self.slideshow_last_time = now

    # ------------------------------------------------------------------
    # Zoom
    # ------------------------------------------------------------------

    def zoom_toggle(self) -> None:
        """Toggle discrete 2× zoom mode."""
        self.zoom_active = not self.zoom_active
        self.zoom_scale = 2.0 if self.zoom_active else 1.0
        self.show_image()

    def exit_zoom_mode(self) -> None:
        """Deactivate both discrete and fine zoom modes."""
        self.zoom_active = False
        self.fine_zoom_active = False
        self.zoom_scale = 1.0
        self.show_image()

    # ------------------------------------------------------------------
    # Marking
    # ------------------------------------------------------------------

    def mark_image(self) -> None:
        """Mark the current image index (idempotent — set semantics)."""
        self.marked_images.add(self.current_index)

    # ------------------------------------------------------------------
    # Brightness
    # ------------------------------------------------------------------

    def apply_brightness(self, image: np.ndarray) -> np.ndarray:
        """Return *image* with brightness_offset applied, clamped to [0, 255]."""
        adjusted = image.astype(np.int32) + int(self.brightness_offset)
        return np.clip(adjusted, 0, 255).astype(np.uint8)

    # ------------------------------------------------------------------
    # Stub actions
    # ------------------------------------------------------------------

    def confirm_selection(self) -> None:
        """Confirm the current selection (stub — logs action)."""
        print("Action: confirm_selection")

    def select_activate(self) -> None:
        """Activate the selected item (stub — logs action)."""
        print("Action: select_activate")

    def go_back(self) -> None:
        """Navigate back (stub — logs action)."""
        print("Action: go_back")


# Module-level singleton used by action_dispatcher and gesture_engine
viewer = MedicalViewer()
