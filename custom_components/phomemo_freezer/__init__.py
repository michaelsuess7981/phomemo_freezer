from __future__ import annotations

import base64
from datetime import date
import logging
from pathlib import Path
from typing import Any
import uuid

import aiohttp
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
import voluptuous as vol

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
    SERVICE_CHECK_IN,
    SERVICE_CHECK_OUT,
    SERVICE_CREATE_AND_PRINT,
    SERVICE_SCAN_CODE,
    STORAGE_KEY,
    STORAGE_VERSION,
)
from .renderer import build_label

_LOGGER = logging.getLogger(__name__)
PLATFORMS: list[str] = ["sensor"]


def _cfg(entry: ConfigEntry) -> dict[str, Any]:
    return {**entry.data, **entry.options}


def _parse_code(raw_code: str) -> tuple[str | None, str]:
    parts = [p.strip() for p in raw_code.strip().split(":")]
    if len(parts) >= 3 and parts[0].upper() == "FZ":
        return parts[1].upper(), parts[2]
    return None, raw_code.strip()


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    card_path = Path(__file__).parent / "frontend" / "phomemo-freezer-card.js"
    if card_path.exists():
        await hass.http.async_register_static_paths(
            [
                StaticPathConfig(
                    f"/{DOMAIN}/phomemo-freezer-card.js",
                    str(card_path),
                    cache_headers=False,
                )
            ]
        )
        add_extra_js_url(hass, f"/{DOMAIN}/phomemo-freezer-card.js")

    output_dir = Path(hass.config.path("www", DOMAIN))
    store = Store[dict[str, Any]](hass, STORAGE_VERSION, STORAGE_KEY)
    data = await store.async_load() or {"items": {}}

    bucket: dict[str, Any] = {
        "store": store,
        "data": data,
        "config": _cfg(entry),
    }
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = bucket

    async def _save() -> None:
        await store.async_save(data)

    async def _send_to_relay(payload: dict[str, Any]) -> None:
        cfg = _cfg(entry)
        relay_url = (cfg.get(CONF_RELAY_URL) or "").strip()
        if not relay_url:
            _LOGGER.info(
                "Kein M220-Relay konfiguriert – Etikett gespeichert unter: %s",
                payload.get("preview_url"),
            )
            return

        timeout = aiohttp.ClientTimeout(total=15)
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(relay_url, json=payload) as resp:
                    resp.raise_for_status()
        except Exception as err:
            raise HomeAssistantError(f"M220-Relay fehlgeschlagen: {err}") from err

    async def _set_status(raw_code: str, target_status: str | None) -> None:
        prefix, item_id = _parse_code(raw_code)
        item = data["items"].get(item_id)
        if not item:
            raise HomeAssistantError(f"Unbekannter Tiefkühl-Code: {item_id}")

        if target_status is None:
            mode = _cfg(entry).get(CONF_DEFAULT_QR_MODE, DEFAULT_QR_MODE)
            if prefix == "IN":
                target_status = "stored"
            elif prefix == "OUT":
                target_status = "taken"
            elif mode == "in":
                target_status = "stored"
            elif mode == "out":
                target_status = "taken"
            else:
                target_status = "taken" if item.get("status") == "stored" else "stored"

        item["status"] = target_status
        await _save()
        action = "in" if target_status == "stored" else "out"
        hass.bus.async_fire(
            f"{DOMAIN}_inventory_changed", {"action": action, "item": item}
        )

    async def handle_create_and_print(call: ServiceCall) -> None:
        cfg = _cfg(entry)
        item_name: str = call.data["item_name"].strip()
        quantity: int = int(call.data.get("quantity", 1))
        freeze_date: str = call.data.get("freeze_date") or date.today().isoformat()
        compartment: str = call.data.get("compartment", "")

        width_mm = int(
            call.data.get("width_mm") or cfg.get(CONF_LABEL_WIDTH_MM, DEFAULT_WIDTH_MM)
        )
        height_mm = int(
            call.data.get("height_mm")
            or cfg.get(CONF_LABEL_HEIGHT_MM, DEFAULT_HEIGHT_MM)
        )
        dpi = int(call.data.get("dpi") or cfg.get(CONF_DPI, DEFAULT_DPI))
        printer_model = cfg.get(CONF_PRINTER_MODEL, DEFAULT_PRINTER_MODEL)
        bluetooth_mac = cfg.get(CONF_BLUETOOTH_MAC, "")
        qr_mode = cfg.get(CONF_DEFAULT_QR_MODE, DEFAULT_QR_MODE)

        created_ids: list[str] = []
        last_preview_url: str | None = None

        for _ in range(quantity):
            item_id = uuid.uuid4().hex[:8]
            created_ids.append(item_id)
            qr_in = f"FZ:IN:{item_id}"
            qr_out = f"FZ:OUT:{item_id}"
            qr_active = qr_in if qr_mode == "in" else qr_out
            preview_url = f"/local/{DOMAIN}/{item_id}.png"
            last_preview_url = preview_url

            label_data = {
                "printer_model": printer_model,
                "bluetooth_mac": bluetooth_mac,
                "format": f"{width_mm}x{height_mm}",
                "width_mm": width_mm,
                "height_mm": height_mm,
                "dpi": dpi,
                "item_id": item_id,
                "name": item_name,
                "freeze_date": freeze_date,
                "compartment": compartment,
                "qr_mode": qr_mode,
                "qr_active": qr_active,
                "qr_in": qr_in,
                "qr_out": qr_out,
                "preview_url": preview_url,
            }

            png_path = await hass.async_add_executor_job(
                build_label, label_data, output_dir
            )
            image_b64 = await hass.async_add_executor_job(
                lambda p=png_path: base64.b64encode(p.read_bytes()).decode("ascii")
            )
            label_data["image_base64"] = image_b64

            data["items"][item_id] = {
                "id": item_id,
                "name": item_name,
                "freeze_date": freeze_date,
                "compartment": compartment,
                "status": "stored",
                "preview_url": preview_url,
                "width_mm": width_mm,
                "height_mm": height_mm,
            }

            await _send_to_relay(label_data)

        await _save()
        hass.bus.async_fire(
            f"{DOMAIN}_label_printed",
            {
                "ids": created_ids,
                "name": item_name,
                "count": len(created_ids),
                "preview_url": last_preview_url,
                "width_mm": width_mm,
                "height_mm": height_mm,
            },
        )

    async def handle_check_in(call: ServiceCall) -> None:
        await _set_status(call.data["code"], "stored")

    async def handle_check_out(call: ServiceCall) -> None:
        await _set_status(call.data["code"], "taken")

    async def handle_scan_code(call: ServiceCall) -> None:
        await _set_status(call.data["code"], None)

    hass.services.async_register(
        DOMAIN,
        SERVICE_CREATE_AND_PRINT,
        handle_create_and_print,
        schema=vol.Schema(
            {
                vol.Required("item_name"): str,
                vol.Optional("quantity", default=1): vol.All(
                    int, vol.Range(min=1, max=50)
                ),
                vol.Optional("freeze_date"): str,
                vol.Optional("compartment", default=""): str,
                vol.Optional("width_mm"): vol.All(int, vol.Range(min=20, max=100)),
                vol.Optional("height_mm"): vol.All(int, vol.Range(min=15, max=100)),
                vol.Optional("dpi"): vol.All(int, vol.Range(min=100, max=600)),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_CHECK_IN,
        handle_check_in,
        schema=vol.Schema({vol.Required("code"): str}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_CHECK_OUT,
        handle_check_out,
        schema=vol.Schema({vol.Required("code"): str}),
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_SCAN_CODE,
        handle_scan_code,
        schema=vol.Schema({vol.Required("code"): str}),
    )

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    bucket = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if bucket is not None:
        bucket["config"] = _cfg(entry)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok
