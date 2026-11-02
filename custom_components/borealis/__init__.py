from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import BorealisApiClient, BorealisApiError, BorealisCannotConnectError
from .const import CONF_HOST, DEFAULT_PORT, DOMAIN
from .coordinator import BorealisCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.LIGHT]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    # Home Assistant's shared session: nothing to close, including when
    # setup stops early below.
    api = BorealisApiClient(entry.data[CONF_HOST], async_get_clientsession(hass), DEFAULT_PORT)

    try:
        diagnostics = await api.get_diagnostics()
    except (BorealisCannotConnectError, BorealisApiError) as exc:
        raise ConfigEntryNotReady(f"Cannot connect to Borealis at {entry.data[CONF_HOST]}") from exc

    # Entries made before the light reported a stable ID are keyed by host;
    # re-key them by the ID so zeroconf can find the light at a new address.
    device_id = diagnostics.get("id")
    if device_id and entry.unique_id != device_id:
        hass.config_entries.async_update_entry(entry, unique_id=device_id)

    device_info = {
        "identifiers": {(DOMAIN, entry.entry_id)},
        "name": diagnostics.get("name", "Borealis"),
        "manufacturer": "Boreal Micro",
        "model": diagnostics.get("model_name", "Borealis controller"),
        "model_id": diagnostics.get("model"),
        "hw_version": diagnostics.get("hardware_version"),
        "sw_version": diagnostics.get("firmware_version"),
    }

    coordinator = BorealisCoordinator(hass, api, device_info)
    await coordinator.async_config_entry_first_refresh()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {"coordinator": coordinator}

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    # Renaming the device in Home Assistant sets its name_by_user. Send that
    # to the light, so the app and Matter see it, then make it the device's
    # own name and clear name_by_user — otherwise it would hide every later
    # rename made on the light.
    @callback
    def _on_device_updated(event: Event) -> None:
        if event.data.get("action") != "update" or "name_by_user" not in event.data.get("changes", {}):
            return
        registry = dr.async_get(hass)
        device = registry.async_get(event.data["device_id"])
        if device is None or device.name_by_user is None:
            return
        if (DOMAIN, entry.entry_id) not in device.identifiers:
            return
        hass.async_create_task(_push_name(device.id, device.name_by_user))

    async def _push_name(device_id: str, name: str) -> None:
        try:
            stored = await api.set_name(name)
        except (BorealisCannotConnectError, BorealisApiError) as exc:
            # Leave name_by_user in place so Home Assistant keeps showing it.
            _LOGGER.warning("Couldn't rename Borealis light to %r: %s", name, exc)
            return
        coordinator.device_info["name"] = stored
        dr.async_get(hass).async_update_device(device_id, name=stored, name_by_user=None)

    entry.async_on_unload(hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, _on_device_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unloaded
