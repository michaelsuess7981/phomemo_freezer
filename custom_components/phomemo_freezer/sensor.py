from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_BLUETOOTH_MAC, CONF_PRINTER_MODEL, DEFAULT_PRINTER_MODEL, DOMAIN


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    bucket = hass.data[DOMAIN][entry.entry_id]
    async_add_entities(
        [
            FreezerCountSensor(hass, entry, bucket),
            LastLabelSensor(hass, entry, bucket),
        ]
    )


class _BaseFreezerSensor(SensorEntity):
    _attr_has_entity_name = True

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, bucket: dict) -> None:
        self.hass = hass
        self._entry = entry
        self._bucket = bucket

    @property
    def device_info(self) -> DeviceInfo:
        cfg = self._bucket["config"]
        return DeviceInfo(
            identifiers={(DOMAIN, self._entry.entry_id)},
            name="Phomemo M220 Tiefkühler",
            manufacturer="Phomemo",
            model=cfg.get(CONF_PRINTER_MODEL, DEFAULT_PRINTER_MODEL),
            serial_number=cfg.get(CONF_BLUETOOTH_MAC) or None,
        )


class FreezerCountSensor(_BaseFreezerSensor):
    _attr_name = "Bestand"
    _attr_icon = "mdi:fridge"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, bucket: dict) -> None:
        super().__init__(hass, entry, bucket)
        self._attr_unique_id = f"{entry.entry_id}_count"

    @property
    def native_value(self) -> int:
        items = self._bucket["data"].get("items", {})
        return sum(1 for v in items.values() if v.get("status") == "stored")

    @property
    def extra_state_attributes(self) -> dict:
        items = self._bucket["data"].get("items", {})
        stored = [v for v in items.values() if v.get("status") == "stored"]
        return {"stored_items": stored}

    async def async_added_to_hass(self) -> None:
        @callback
        def _refresh(_event) -> None:
            self.async_write_ha_state()

        self.async_on_remove(
            self.hass.bus.async_listen(f"{DOMAIN}_label_printed", _refresh)
        )
        self.async_on_remove(
            self.hass.bus.async_listen(f"{DOMAIN}_inventory_changed", _refresh)
        )


class LastLabelSensor(_BaseFreezerSensor):
    _attr_name = "Letztes Etikett"
    _attr_icon = "mdi:printer-pos-label"

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, bucket: dict) -> None:
        super().__init__(hass, entry, bucket)
        self._attr_unique_id = f"{entry.entry_id}_last_label"
        self._last_name: str | None = None
        self._last_ids: list[str] = []
        self._last_preview_url: str | None = None

    @property
    def native_value(self) -> str | None:
        return self._last_name

    @property
    def extra_state_attributes(self) -> dict:
        return {
            "item_ids": self._last_ids,
            "preview_url": self._last_preview_url,
        }

    async def async_added_to_hass(self) -> None:
        @callback
        def _on_printed(event) -> None:
            self._last_name = event.data.get("name")
            self._last_ids = event.data.get("ids", [])
            self._last_preview_url = event.data.get("preview_url")
            self.async_write_ha_state()

        self.async_on_remove(
            self.hass.bus.async_listen(f"{DOMAIN}_label_printed", _on_printed)
        )
