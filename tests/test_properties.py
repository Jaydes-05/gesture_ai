"""
Property-based tests for the Medical Image Gesture Control feature.
Uses Hypothesis with @settings(max_examples=100).

Tag format: # Feature: medical-image-gesture-control, Property {N}: {property_text}
"""

from __future__ import annotations

import os
import string
import tempfile
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from medical_viewer import MedicalViewer


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

SAFE_FILENAME_CHARS = string.ascii_letters + string.digits + "_-"


def _safe_stem() -> st.SearchStrategy[str]:
    """Generate non-empty filename stems that are safe on all platforms."""
    return st.text(
        alphabet=SAFE_FILENAME_CHARS,
        min_size=1,
        max_size=20,
    )


# ---------------------------------------------------------------------------
# Property 8: load_images returns files in case-insensitive alphabetical order
# Feature: medical-image-gesture-control, Property 8: load_images returns files
# in case-insensitive alphabetical order
# Validates: Requirements 4.1, 4.2
# ---------------------------------------------------------------------------

SUPPORTED_EXTENSIONS = [".jpg", ".jpeg", ".png"]


@settings(max_examples=100)
@given(
    stems=st.lists(_safe_stem(), min_size=1, max_size=20, unique=True),
    extensions=st.lists(
        st.sampled_from(SUPPORTED_EXTENSIONS + [".JPG", ".JPEG", ".PNG"]),
        min_size=1,
        max_size=20,
    ),
)
def test_load_images_ordering(stems: list[str], extensions: list[str]) -> None:
    """
    **Property 8: load_images returns files in case-insensitive alphabetical order**
    **Validates: Requirements 4.1, 4.2**

    For any directory containing a set of .jpg, .jpeg, or .png files,
    load_images() should return them sorted in case-insensitive alphabetical
    order, and the current index should be set to 0.
    """
    # Pair each stem with an extension (cycle extensions if fewer than stems)
    pairs = [(stems[i], extensions[i % len(extensions)]) for i in range(len(stems))]

    with tempfile.TemporaryDirectory() as tmpdir:
        created: list[str] = []
        for stem, ext in pairs:
            filename = stem + ext
            filepath = Path(tmpdir) / filename
            filepath.touch()
            created.append(filename)

        viewer = MedicalViewer()
        viewer.load_images(tmpdir)

        # current_index must be 0 after loading
        assert viewer.current_index == 0

        # scan_series must be sorted case-insensitively by filename
        loaded_names = [Path(p).name for p in viewer.scan_series]
        expected_names = sorted(
            [n for n in created if Path(n).suffix.lower() in {".jpg", ".jpeg", ".png"}],
            key=lambda n: n.lower(),
        )
        assert loaded_names == expected_names


# ---------------------------------------------------------------------------
# Property 9: load_images raises correct errors for invalid inputs
# Feature: medical-image-gesture-control, Property 9: load_images raises correct
# errors for invalid inputs
# Validates: Requirements 4.3, 4.4
# ---------------------------------------------------------------------------

@settings(max_examples=100)
@given(
    suffix=st.text(
        alphabet=SAFE_FILENAME_CHARS,
        min_size=1,
        max_size=20,
    )
)
def test_load_images_nonexistent_raises_file_not_found(suffix: str) -> None:
    """
    **Property 9 (part A): load_images raises FileNotFoundError for non-existent paths**
    **Validates: Requirements 4.3**

    For any path that does not exist on the filesystem, load_images() should
    raise FileNotFoundError.
    """
    nonexistent = f"/tmp/__nonexistent_kiro_test_{suffix}__"
    # Make sure it really doesn't exist
    if Path(nonexistent).exists():
        pytest.skip("Path unexpectedly exists; skipping this example")

    viewer = MedicalViewer()
    with pytest.raises(FileNotFoundError):
        viewer.load_images(nonexistent)


@settings(max_examples=100)
@given(
    filenames=st.lists(
        st.text(
            alphabet=SAFE_FILENAME_CHARS,
            min_size=1,
            max_size=20,
        ).map(lambda s: s + ".txt"),  # unsupported extension
        min_size=0,
        max_size=10,
    )
)
def test_load_images_no_images_raises_value_error(filenames: list[str]) -> None:
    """
    **Property 9 (part B): load_images raises ValueError for directories with no images**
    **Validates: Requirements 4.4**

    For any existing directory that contains no .jpg, .jpeg, or .png files,
    load_images() should raise ValueError.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create only non-image files
        for name in filenames:
            (Path(tmpdir) / name).touch()

        viewer = MedicalViewer()
        with pytest.raises(ValueError):
            viewer.load_images(tmpdir)
