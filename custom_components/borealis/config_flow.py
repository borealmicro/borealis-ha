from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .api import BorealisApiClient, BorealisApiError, BorealisCannotConnectError
from .const import CONF_HOST, DEFAULT_PORT, DOMAIN


class BorealisConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._host: str | None = None
        self._name: str | None = None

    async def _probe(self, host: str) -> tuple[str, str]:
        """Check the light answers. Returns its unique ID (its stable device
        ID, or the host for firmware without one) and its name."""
        api = BorealisApiClient(host, async_get_clientsession(self.hass), DEFAULT_PORT)
        diagnostics = await api.get_diagnostics()
        return diagnostics.get("id") or host, diagnostics.get("name") or "Borealis"

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            try:
                unique_id, name = await self._probe(host)
            except (BorealisCannotConnectError, BorealisApiError):
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(unique_id)
                self._abort_if_unique_id_configured(updates={CONF_HOST: host})
                return self.async_create_entry(title=name, data={CONF_HOST: host})

        return self.async_show_form(
            step_id="user",
            # Keeps what was typed when connecting fails.
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema({vol.Required(CONF_HOST): str}), user_input
            ),
            errors=errors,
        )

    async def async_step_zeroconf(
        self, discovery_info: ZeroconfServiceInfo
    ) -> ConfigFlowResult:
        if discovery_info.ip_address.version != 4:
            return self.async_abort(reason="not_ipv4_address")
        host = str(discovery_info.ip_address)

        # The light's stable ID (mDNS TXT "id"): if it's already set up, this
        # updates its host — which is how it's found again after its IP
        # address changes — and reloads it.
        device_id = discovery_info.properties.get("id")
        await self.async_set_unique_id(device_id or host)
        self._abort_if_unique_id_configured(updates={CONF_HOST: host})

        try:
            _, name = await self._probe(host)
        except (BorealisCannotConnectError, BorealisApiError):
            return self.async_abort(reason="cannot_connect")

        self._host = host
        self._name = name
        self.context["title_placeholders"] = {"name": name}
        return await self.async_step_zeroconf_confirm()

    async def async_step_zeroconf_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(title=self._name, data={CONF_HOST: self._host})

        self._set_confirm_only()
        return self.async_show_form(
            step_id="zeroconf_confirm",
            description_placeholders={"name": self._name, "host": self._host},
        )
