"""Plugin registry: one lookup table from camera module key to detector.

`modules` on a camera row is a JSON object such as
`{"fire_smoke": true, "fall": false}`. The registry answers "which of the
registered detectors are switched on for this camera?" and nothing else.
Plugins that are enabled but not yet implemented are reported as missing rather
than silently ignored.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from app.core.config import Settings, get_settings
from app.detection.accident import AccidentDetector
from app.detection.base import Detection, DetectorPlugin
from app.detection.fall import FallDetector
from app.detection.fire import FireSmokeDetector
from app.detection.panic import PanicDetector
from app.detection.violence import ViolenceDetector
from app.ingest.frame import Frame


class PluginRegistry:
    def __init__(self) -> None:
        self._plugins: dict[str, DetectorPlugin] = {}

    def register(self, plugin: DetectorPlugin, *, replace: bool = False) -> None:
        key = plugin.module_key
        if not key:
            raise ValueError("plugin.module_key must not be empty")
        if key in self._plugins and not replace:
            raise ValueError(f"a plugin is already registered for module {key!r}")
        self._plugins[key] = plugin

    def get(self, module_key: str) -> DetectorPlugin:
        try:
            return self._plugins[module_key]
        except KeyError:
            raise KeyError(
                f"no detector registered for module {module_key!r}; "
                f"available: {sorted(self._plugins)}"
            ) from None

    def maybe(self, module_key: str) -> DetectorPlugin | None:
        return self._plugins.get(module_key)

    def all(self) -> dict[str, DetectorPlugin]:
        return dict(self._plugins)

    def module_keys(self) -> list[str]:
        return list(self._plugins)

    def enabled_for(self, modules: Mapping[str, bool] | None) -> list[str]:
        """Registered modules this camera has switched on."""
        return [key for key in self._plugins if bool((modules or {}).get(key))]

    def unregistered_for(self, modules: Mapping[str, bool] | None) -> list[str]:
        """Modules switched on for the camera that no plugin implements yet."""
        return sorted(
            key for key, enabled in (modules or {}).items() if enabled and key not in self._plugins
        )

    def detect(
        self, module_key: str, frame: Frame, *, observed_at: datetime | None = None
    ) -> list[Detection]:
        plugin = self.get(module_key)
        if observed_at is None:
            return plugin.detect(frame)
        return plugin.detect(frame, observed_at=observed_at)

    def health(self) -> dict[str, Any]:
        return {key: plugin.health() for key, plugin in self._plugins.items()}


def build_registry(settings: Settings | None = None) -> PluginRegistry:
    """The registry the application uses.

    Constructing it must stay cheap: no checkpoint is read until the first
    frame reaches the plugin.
    """
    settings = settings or get_settings()
    registry = PluginRegistry()
    registry.register(FireSmokeDetector.from_settings(settings))
    registry.register(FallDetector.from_settings(settings))
    registry.register(ViolenceDetector.from_settings(settings))
    registry.register(AccidentDetector.from_settings(settings))
    registry.register(PanicDetector.from_settings(settings))
    return registry
