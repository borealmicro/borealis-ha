from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import BorealisApiClient, BorealisCannotConnectError, BorealisApiError
from .const import DOMAIN, EFFECT_NONE, POLL_INTERVAL

_LOGGER = logging.getLogger(__name__)


def hex_to_rgb(value: str | None) -> tuple[int, int, int] | None:
    """An API "#RRGGBB" colour as (r, g, b), or None if malformed."""
    if not value or len(value) != 7 or not value.startswith("#"):
        return None
    try:
        return tuple(int(value[i : i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]
    except ValueError:
        return None


class BorealisCoordinator(DataUpdateCoordinator):
    def __init__(self, hass: HomeAssistant, api: BorealisApiClient, device_info: dict) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=POLL_INTERVAL),
        )
        self.api = api
        self.device_info = device_info

    async def _async_update_data(self) -> dict:
        try:
            lights, scenes_data = await asyncio.gather(
                self.api.get_lights(),
                self.api.get_scenes(),
            )
        except (BorealisCannotConnectError, BorealisApiError) as exc:
            raise UpdateFailed(str(exc)) from exc

        active_id = scenes_data["active_scene_id"]
        scenes = scenes_data["scenes"]

        active_scene = next((s for s in scenes if s["scene_id"] == active_id), None)
        effect = active_scene["name"] if active_scene else EFFECT_NONE

        self._sync_device_name(lights.get("name"))

        r, g, b = lights.get("r", 255), lights.get("g", 240), lights.get("b", 200)
        return {
            "on":              lights["on"],
            "brightness":      lights["brightness"],
            "r":               r,
            "g":               g,
            "b":               b,
            # The colour that best represents the tiles: the running scene's
            # most vivid palette colour, else the direct colour.
            "display_rgb":     hex_to_rgb(lights.get("display_color")) or (r, g, b),
            "scenes":          scenes,
            "active_scene_id": active_id,
            "effect":          effect,
        }

    def _sync_device_name(self, name: str | None) -> None:
        """Follow renames made on the light (from the app, or a Matter
        controller). A name the user set in Home Assistant still shows over
        it; see async_setup_entry for how those reach the light."""
        if not name or name == self.device_info.get("name"):
            return
        self.device_info["name"] = name
        registry = dr.async_get(self.hass)
        device = registry.async_get_device(identifiers=self.device_info["identifiers"])
        if device is not None:
            registry.async_update_device(device.id, name=name)
