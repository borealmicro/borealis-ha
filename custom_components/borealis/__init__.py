from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import BorealisApiClient, BorealisApiError, BorealisCannotConnectError
from .const import CONF_HOST, DEFAULT_PORT, DOMAIN
from .coordinator import BorealisCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.LIGHT]

type BorealisConfigEntry = ConfigEntry[BorealisCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: BorealisConfigEntry) -> bool:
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

    key = entry.unique_id or entry.entry_id
    _migrate_ids(hass, entry, key)

    device_info = {
        "identifiers": {(DOMAIN, key)},
        "name": diagnostics.get("name", "Borealis"),
        "manufacturer": "Boreal Micro",
        "model": diagnostics.get("model_name", "Borealis controller"),
        "model_id": diagnostics.get("model"),
        "hw_version": diagnostics.get("hardware_version"),
        "sw_version": diagnostics.get("firmware_version"),
    }

    coordinator = BorealisCoordinator(hass, entry, api, device_info)
    coordinator.apply_name(device_info["name"])  # retitles entries named by IP address
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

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
        if not device.identifiers & coordinator.device_info["identifiers"]:
            return
        entry.async_create_task(hass, _push_name(device.id, device.name_by_user))

    async def _push_name(device_id: str, name: str) -> None:
        try:
            stored = await api.set_name(name)
        except (BorealisCannotConnectError, BorealisApiError) as exc:
            # Leave name_by_user in place so Home Assistant keeps showing it.
            _LOGGER.warning("Couldn't rename Borealis light to %r: %s", name, exc)
            return
        coordinator.apply_name(stored)
        dr.async_get(hass).async_update_device(device_id, name=stored, name_by_user=None)

    entry.async_on_unload(hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, _on_device_updated))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: BorealisConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


@callback
def _migrate_ids(hass: HomeAssistant, entry: ConfigEntry, key: str) -> None:
    """Move the device and light set up by earlier versions, which were keyed
    by the config entry ID, to the light's own ID. Keeps their names, areas
    and entity IDs."""
    if key == entry.entry_id:
        return

    dev_reg = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(dev_reg, entry.entry_id):
        if (DOMAIN, entry.entry_id) in device.identifiers:
            dev_reg.async_update_device(device.id, new_identifiers={(DOMAIN, key)})

    ent_reg = er.async_get(hass)
    old_entity = ent_reg.async_get_entity_id(Platform.LIGHT, DOMAIN, f"{entry.entry_id}_light")
    if old_entity is not None and ent_reg.async_get_entity_id(Platform.LIGHT, DOMAIN, key) is None:
        ent_reg.async_update_entity(old_entity, new_unique_id=key)
