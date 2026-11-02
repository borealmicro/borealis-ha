from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.components import zeroconf
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import BorealisApiClient, BorealisApiError, BorealisCannotConnectError
from .const import CONF_HOST, DEFAULT_PORT, DOMAIN


class BorealisConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._host: str | None = None

    async def _test_connection(self, host: str) -> str:
        """Check the light answers; returns its unique ID — its stable
        device ID, or the host for firmware without one."""
        api = BorealisApiClient(host, async_get_clientsession(self.hass), DEFAULT_PORT)
        diagnostics = await api.get_diagnostics()
        return diagnostics.get("id") or host

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            try:
                unique_id = await self._test_connection(host)
            except (BorealisCannotConnectError, BorealisApiError):
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                return self.async_create_entry(title=f"Borealis ({host})", data={CONF_HOST: host})

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema({vol.Required(CONF_HOST): str}),
            errors=errors,
        )

    async def async_step_zeroconf(
        self, discovery_info: zeroconf.ZeroconfServiceInfo
    ) -> FlowResult:
        host = discovery_info.host
        # The light's stable ID (mDNS TXT "id"): if it's already set up, this
        # updates its host — which is how it's found again after its IP
        # address changes — and reloads it.
        device_id = discovery_info.properties.get("id")
        await self.async_set_unique_id(device_id or host)
        self._abort_if_unique_id_configured(updates={CONF_HOST: host})

        try:
            await self._test_connection(host)
        except (BorealisCannotConnectError, BorealisApiError):
            return self.async_abort(reason="cannot_connect")

        self._host = host
        self.context["title_placeholders"] = {"host": host}
        return await self.async_step_zeroconf_confirm()

    async def async_step_zeroconf_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            return self.async_create_entry(
                title=f"Borealis ({self._host})",
                data={CONF_HOST: self._host},
            )

        return self.async_show_form(
            step_id="zeroconf_confirm",
            description_placeholders={"host": self._host},
        )
