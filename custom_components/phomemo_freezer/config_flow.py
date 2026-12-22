from __future__ import annotations

from typing import Any
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult

from .const import (
    CONF_BLUETOOTH_MAC,
    CONF_DEFAULT_QR_MODE,
    CONF_DPI,
    CONF_LABEL_HEIGHT_MM,
    CONF_LABEL_WIDTH_MM,
    CONF_PRINTER_MODEL,
    CONF_RELAY_URL,
    DEFAULT_DPI,
    DEFAULT_HEIGHT_MM,
    DEFAULT_PRINTER_MODEL,
    DEFAULT_QR_MODE,
    DEFAULT_WIDTH_MM,
    DOMAIN,
)


def _schema(defaults: dict[str, Any]) -> vol.Schema:
    return vol.Schema(
        {
            vol.Optional(
                CONF_PRINTER_MODEL,
                default=defaults.get(CONF_PRINTER_MODEL, DEFAULT_PRINTER_MODEL),
            ): str,
            vol.Optional(
                CONF_RELAY_URL,
                default=defaults.get(CONF_RELAY_URL, ""),
            ): str,
            vol.Optional(
                CONF_BLUETOOTH_MAC,
                default=defaults.get(CONF_BLUETOOTH_MAC, ""),
            ): str,
            vol.Optional(
                CONF_DEFAULT_QR_MODE,
                default=defaults.get(CONF_DEFAULT_QR_MODE, DEFAULT_QR_MODE),
            ): vol.In(["toggle", "out", "in"]),
            vol.Optional(
                CONF_LABEL_WIDTH_MM,
                default=defaults.get(CONF_LABEL_WIDTH_MM, DEFAULT_WIDTH_MM),
            ): int,
            vol.Optional(
                CONF_LABEL_HEIGHT_MM,
                default=defaults.get(CONF_LABEL_HEIGHT_MM, DEFAULT_HEIGHT_MM),
            ): int,
            vol.Optional(
                CONF_DPI,
                default=defaults.get(CONF_DPI, DEFAULT_DPI),
            ): int,
        }
    )


class PhomemoFreezerConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            return self.async_create_entry(
                title="Phomemo M220 Tiefkühler",
                data=user_input,
            )
        return self.async_show_form(step_id="user", data_schema=_schema({}))

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        return PhomemoFreezerOptionsFlow(config_entry)


class PhomemoFreezerOptionsFlow(config_entries.OptionsFlow):
    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        current = {**self._config_entry.data, **self._config_entry.options}
        return self.async_show_form(step_id="init", data_schema=_schema(current))
