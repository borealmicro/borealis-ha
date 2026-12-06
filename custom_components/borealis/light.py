from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS,
    ATTR_EFFECT,
    ATTR_RGB_COLOR,
    EFFECT_OFF,
    ColorMode,
    LightEntity,
    LightEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import BorealisApiError, BorealisCannotConnectError
from . import BorealisConfigEntry
from .coordinator import BorealisCoordinator, hex_to_rgb


async def async_setup_entry(
    hass: HomeAssistant,
    entry: BorealisConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([BorealisLight(entry.runtime_data)])


class BorealisLight(CoordinatorEntity[BorealisCoordinator], LightEntity):
    _attr_supported_color_modes = {ColorMode.RGB}
    _attr_color_mode = ColorMode.RGB
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_has_entity_name = True
    _attr_name = None  # use device name as entity name

    def __init__(self, coordinator: BorealisCoordinator) -> None:
        super().__init__(coordinator)
        # One light per controller: the device's own key (the light's ID).
        (_, key), = coordinator.device_info["identifiers"]
        self._attr_unique_id = key
        self._attr_device_info = DeviceInfo(**coordinator.device_info)

    @property
    def is_on(self) -> bool:
        return self.coordinator.data["on"]

    @property
    def brightness(self) -> int:
        return self.coordinator.data["brightness"]

    @property
    def rgb_color(self) -> tuple[int, int, int]:
        return tuple(self.coordinator.data["display_rgb"])  # type: ignore[return-value]

    @property
    def effect_list(self) -> list[str]:
        scenes = self.coordinator.data["scenes"]
        return [EFFECT_OFF] + [s["name"] for s in scenes]

    @property
    def effect(self) -> str:
        return self.coordinator.data["effect"]

    async def async_turn_on(self, **kwargs: Any) -> None:
        try:
            await self._turn_on(**kwargs)
        except (BorealisCannotConnectError, BorealisApiError) as exc:
            raise HomeAssistantError(f"Couldn't update {self.coordinator.device_info['name']}: {exc}") from exc

    async def _turn_on(self, **kwargs: Any) -> None:
        new_data = dict(self.coordinator.data)

        if not self.is_on:
            await self.coordinator.api.set_power(True)
            new_data["on"] = True

        if ATTR_BRIGHTNESS in kwargs:
            bri = kwargs[ATTR_BRIGHTNESS]
            await self.coordinator.api.set_brightness(bri)
            new_data["brightness"] = bri

        if ATTR_RGB_COLOR in kwargs:
            r, g, b = kwargs[ATTR_RGB_COLOR]
            await self.coordinator.api.set_color(r, g, b)
            new_data["r"] = r
            new_data["g"] = g
            new_data["b"] = b
            new_data["display_rgb"] = (r, g, b)
            new_data["active_scene_id"] = 0
            new_data["effect"] = EFFECT_OFF
        elif ATTR_EFFECT in kwargs:
            effect = kwargs[ATTR_EFFECT]
            if effect == EFFECT_OFF:
                # Setting a colour stops the running scene; re-send the
                # current direct colour to return to it.
                d = self.coordinator.data
                await self.coordinator.api.set_color(d["r"], d["g"], d["b"])
                new_data["display_rgb"] = (d["r"], d["g"], d["b"])
                new_data["active_scene_id"] = 0
                new_data["effect"] = EFFECT_OFF
            else:
                scene = next(
                    (s for s in self.coordinator.data["scenes"] if s["name"] == effect), None
                )
                if scene:
                    await self.coordinator.api.activate_scene(scene["scene_id"])
                    new_data["active_scene_id"] = scene["scene_id"]
                    new_data["effect"] = effect
                    new_data["display_rgb"] = (
                        _most_vivid(scene.get("palette", [])) or new_data["display_rgb"]
                    )

        self.coordinator.async_set_updated_data(new_data)

    async def async_turn_off(self, **kwargs: Any) -> None:
        try:
            await self.coordinator.api.set_power(False)
        except (BorealisCannotConnectError, BorealisApiError) as exc:
            raise HomeAssistantError(f"Couldn't turn off {self.coordinator.device_info['name']}: {exc}") from exc
        self.coordinator.async_set_updated_data({**self.coordinator.data, "on": False})


def _most_vivid(palette: list[str]) -> tuple[int, int, int] | None:
    """The palette colour the light reports as its display colour (see
    scene_engine_get_display_color): highest chroma, then brightest."""
    best, best_score = None, -1
    for colour in palette:
        rgb = hex_to_rgb(colour)
        if rgb is None:
            continue
        score = (max(rgb) - min(rgb)) * 256 + max(rgb)
        if score > best_score:
            best, best_score = rgb, score
    return best
