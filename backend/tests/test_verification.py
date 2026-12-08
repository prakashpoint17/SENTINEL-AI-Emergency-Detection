"""Stage 2: structural-motion verification rejects static look-alikes."""

from __future__ import annotations

import numpy as np
from app.detection.base import BoundingBox
from app.detection.verify import StructuralMotionVerifier, VerificationPolicy
from app.ingest.frame import Frame

BOX = BoundingBox(0.0, 0.0, 1.0, 1.0)


def _frame(image: np.ndarray) -> Frame:
    return Frame(camera_id="cam", index=1, captured_at=1.0, image=image)


def _frame_with_square(x: int = 10, brightness: int = 0) -> np.ndarray:
    image = np.zeros((64, 96, 3), np.uint8)
    image[12:44, x : x + 24] = 190
    if brightness:
        image = np.clip(image.astype(np.int16) + brightness, 0, 255).astype(np.uint8)
    return image


def test_identical_patches_are_static():
    verifier = StructuralMotionVerifier(VerificationPolicy(patch=24, min_change=0.035, samples=1))
    assert verifier.evaluate("cam", "fire", _frame(_frame_with_square()), (BOX,)) is False
    assert verifier.evaluate("cam", "fire", _frame(_frame_with_square()), (BOX,)) is False
    assert verifier.change("cam", "fire") == 0.0


def test_brightness_change_is_not_motion():
    """A flickering lamp changes brightness, not structure."""
    verifier = StructuralMotionVerifier(VerificationPolicy(patch=24, min_change=0.035, samples=1))
    verifier.evaluate("cam", "smoke", _frame(_frame_with_square(brightness=0)), (BOX,))
    verifier.evaluate("cam", "smoke", _frame(_frame_with_square(brightness=25)), (BOX,))
    assert verifier.change("cam", "smoke") < 0.01


def test_moving_structure_is_accepted_after_samples():
    verifier = StructuralMotionVerifier(VerificationPolicy(patch=24, min_change=0.035, samples=2))
    assert verifier.evaluate("cam", "fire", _frame(_frame_with_square(x=10)), (BOX,)) is False
    assert verifier.evaluate("cam", "fire", _frame(_frame_with_square(x=16)), (BOX,)) is False
    assert verifier.evaluate("cam", "fire", _frame(_frame_with_square(x=24)), (BOX,)) is True


def test_state_is_per_camera_and_event():
    verifier = StructuralMotionVerifier(VerificationPolicy(patch=16, samples=1))
    verifier.evaluate("cam-a", "fire", _frame(_frame_with_square(x=10)), (BOX,))
    verifier.evaluate("cam-a", "fire", _frame(_frame_with_square(x=24)), (BOX,))
    verifier.evaluate("cam-b", "fire", _frame(_frame_with_square(x=10)), (BOX,))
    assert verifier.change("cam-a", "fire") > 0.035
    assert verifier.change("cam-b", "fire") is None


def test_tiny_box_is_ignored_and_resets():
    verifier = StructuralMotionVerifier(VerificationPolicy(patch=16, samples=1))
    verifier.evaluate("cam", "fire", _frame(_frame_with_square()), (BOX,))
    tiny = BoundingBox(0.5, 0.5, 0.5, 0.5)
    assert verifier.evaluate("cam", "fire", _frame(_frame_with_square()), (tiny,)) is False
    assert verifier.change("cam", "fire") is None
