"""One sampled frame travelling through the pipeline."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

Image = NDArray[np.uint8]


@dataclass(slots=True)
class Frame:
    """A decoded BGR frame plus the metadata the detectors need.

    `captured_at` is a monotonic clock reading: it is only meaningful for
    ordering and latency inside this process, never for display timestamps.
    """

    camera_id: str
    index: int
    captured_at: float
    image: Image

    @property
    def height(self) -> int:
        return int(self.image.shape[0])

    @property
    def width(self) -> int:
        return int(self.image.shape[1])
