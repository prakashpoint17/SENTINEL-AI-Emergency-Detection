"""Small checkpoint helpers shared by the detector plugins.

Keeping them here means every plugin hashes, reads class names and coerces model
outputs the same way, so a new detector cannot accidentally invent a different
definition of "model version".
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any


def file_digest(path: Path, *, chunk_size: int = 1 << 20) -> str:
    """SHA-256 of a checkpoint, used as the short model version."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(chunk_size), b""):
            digest.update(block)
    return digest.hexdigest()


def class_names_of(model: Any) -> dict[int, str]:
    """Read `model.names` as {id: name}, tolerating dict, list and missing."""
    names = getattr(model, "names", None)
    if not names:
        return {}
    if isinstance(names, Mapping):
        return {int(key): str(value) for key, value in names.items()}
    if isinstance(names, Sequence) and not isinstance(names, str):
        return {index: str(value) for index, value in enumerate(names)}
    return {}


def as_list(value: Any) -> list[Any]:
    """Accept a torch tensor, a numpy array or a plain list."""
    if value is None:
        return []
    if hasattr(value, "tolist"):
        return list(value.tolist())
    if isinstance(value, Sequence):
        return list(value)
    return list(value)
