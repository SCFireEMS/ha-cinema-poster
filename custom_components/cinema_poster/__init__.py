"""The Cinema Poster Home Assistant integration."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.helpers import config_validation as cv

from .const import (
    ATTR_ENTRY_ID,
    ATTR_PLAYER_ENTITY_ID,
    DOMAIN,
    FRONTEND_SCRIPT_NAME,
    FRONTEND_SCRIPT_URL,
    PLATFORMS,
    SERVICE_CLEAR_OVERRIDE,
    SERVICE_NEXT_FALLBACK,
    SERVICE_REFRESH,
    SERVICE_SELECT_PLAYER,
    VERSION,
)
from .coordinator import CinemaPosterCoordinator

_LOGGER = logging.getLogger(__name__)

_WWW_DIR = Path(__file__).parent / "www"


async def _async_register_frontend(hass: HomeAssistant) -> None:
    """Serve and register the bundled Cinema Poster Lovelace card."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get("_frontend_registered"):
        return

    card_path = _WWW_DIR / FRONTEND_SCRIPT_NAME
    if not card_path.exists():
        _LOGGER.warning("Bundled Lovelace card not found at %s", card_path)
        return

    # Modern HA (2024.7+) uses async_register_static_paths with StaticPathConfig
    try:
        from homeassistant.components.http import StaticPathConfig

        await hass.http.async_register_static_paths(
            [
                StaticPathConfig(
                    FRONTEND_SCRIPT_URL,
                    str(card_path),
                    cache_headers=False,
                )
            ]
        )
    except (ImportError, AttributeError):
        hass.http.register_static_path(
            FRONTEND_SCRIPT_URL,
            str(card_path),
            cache_headers=False,
        )

    add_extra_js_url(hass, f"{FRONTEND_SCRIPT_URL}?v={VERSION}")
    domain_data["_frontend_registered"] = True
    _LOGGER.debug("Registered Cinema Poster Lovelace card at %s", FRONTEND_SCRIPT_URL)


def _target_coordinators(
    hass: HomeAssistant, entry_id: str | None
) -> list[CinemaPosterCoordinator]:
    """Return matching coordinators for a service call."""
    entries: dict[str, CinemaPosterCoordinator] = hass.data.get(DOMAIN, {}).get(
        "entries", {}
    )
    if entry_id:
        coord = entries.get(entry_id)
        return [coord] if coord else []
    return list(entries.values())


def _async_register_services(hass: HomeAssistant) -> None:
    """Register Cinema Poster domain services once."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    if domain_data.get("_services_registered"):
        return

    async def handle_select_player(call: ServiceCall) -> None:
        player_id: str = call.data[ATTR_PLAYER_ENTITY_ID]
        entry_id: str | None = call.data.get(ATTR_ENTRY_ID)
        for coord in _target_coordinators(hass, entry_id):
            if player_id in coord.media_players:
                coord.async_select_player(player_id)

    async def handle_clear_override(call: ServiceCall) -> None:
        entry_id: str | None = call.data.get(ATTR_ENTRY_ID)
        for coord in _target_coordinators(hass, entry_id):
            coord.async_clear_override()

    async def handle_next_fallback(call: ServiceCall) -> None:
        entry_id: str | None = call.data.get(ATTR_ENTRY_ID)
        for coord in _target_coordinators(hass, entry_id):
            coord.async_next_fallback()

    async def handle_refresh(call: ServiceCall) -> None:
        entry_id: str | None = call.data.get(ATTR_ENTRY_ID)
        for coord in _target_coordinators(hass, entry_id):
            coord.async_recompute()

    hass.services.async_register(
        DOMAIN,
        SERVICE_SELECT_PLAYER,
        handle_select_player,
        schema=vol.Schema(
            {
                vol.Required(ATTR_PLAYER_ENTITY_ID): cv.entity_id,
                vol.Optional(ATTR_ENTRY_ID): cv.string,
            }
        ),
    )

    optional_entry_schema = vol.Schema({vol.Optional(ATTR_ENTRY_ID): cv.string})

    hass.services.async_register(
        DOMAIN,
        SERVICE_CLEAR_OVERRIDE,
        handle_clear_override,
        schema=optional_entry_schema,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_NEXT_FALLBACK,
        handle_next_fallback,
        schema=optional_entry_schema,
    )
    hass.services.async_register(
        DOMAIN,
        SERVICE_REFRESH,
        handle_refresh,
        schema=optional_entry_schema,
    )

    domain_data["_services_registered"] = True


def _async_unregister_services_if_empty(hass: HomeAssistant) -> None:
    """Remove domain services when the last config entry is unloaded."""
    domain_data: dict[str, Any] = hass.data.get(DOMAIN, {})
    entries: dict[str, Any] = domain_data.get("entries", {})
    if entries or not domain_data.get("_services_registered"):
        return

    for service in (
        SERVICE_SELECT_PLAYER,
        SERVICE_CLEAR_OVERRIDE,
        SERVICE_NEXT_FALLBACK,
        SERVICE_REFRESH,
    ):
        hass.services.async_remove(DOMAIN, service)

    domain_data["_services_registered"] = False


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Cinema Poster from a config entry."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    entries: dict[str, CinemaPosterCoordinator] = domain_data.setdefault("entries", {})

    await _async_register_frontend(hass)
    _async_register_services(hass)

    coordinator = CinemaPosterCoordinator(hass, entry)
    entries[entry.entry_id] = coordinator

    await coordinator.async_start()
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(entry.add_update_listener(async_reload_entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Cinema Poster config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        entries: dict[str, CinemaPosterCoordinator] = hass.data.get(DOMAIN, {}).get(
            "entries", {}
        )
        coordinator = entries.pop(entry.entry_id, None)
        if coordinator is not None:
            coordinator.async_stop()
        _async_unregister_services_if_empty(hass)
    return unload_ok


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload Cinema Poster when options are updated."""
    await hass.config_entries.async_reload(entry.entry_id)
