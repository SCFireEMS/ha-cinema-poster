"""Sensor platform for the Cinema Poster integration."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, MODE_IDLE, MODE_PAUSED, MODE_PLAYING, VERSION
from .coordinator import CinemaPosterCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Cinema Poster sensor from a config entry."""
    coordinator: CinemaPosterCoordinator = hass.data[DOMAIN]["entries"][entry.entry_id]
    async_add_entities([CinemaPosterSensor(coordinator, entry)])


class CinemaPosterSensor(SensorEntity):
    """Represents the active Cinema Poster display state."""

    _attr_has_entity_name = True
    _attr_name = "Now Playing"

    def __init__(
        self,
        coordinator: CinemaPosterCoordinator,
        entry: ConfigEntry,
    ) -> None:
        """Initialize the sensor."""
        self._coordinator = coordinator
        self._entry = entry
        self._attr_unique_id = f"{entry.entry_id}_now_playing"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=coordinator.name,
            manufacturer="Cinema Poster",
            model="Lightbox Controller",
            sw_version=VERSION,
            entry_type=DeviceEntryType.SERVICE,
        )

    async def async_added_to_hass(self) -> None:
        """Subscribe to coordinator updates when added to Home Assistant."""
        self.async_on_remove(
            self._coordinator.async_add_listener(self._handle_coordinator_update)
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        """Write updated state when coordinator notifies listeners."""
        self.async_write_ha_state()

    @property
    def native_value(self) -> str:
        """Return the current display mode: playing, paused, or idle."""
        return self._coordinator.data.mode

    @property
    def icon(self) -> str:
        """Return a dynamic theater icon based on playback mode."""
        mode = self._coordinator.data.mode
        if mode == MODE_PLAYING:
            return "mdi:movie-open-play"
        if mode == MODE_PAUSED:
            return "mdi:movie-open-pause"
        if mode == MODE_IDLE:
            return "mdi:movie-roll"
        return "mdi:filmstrip"

    @property
    def entity_picture(self) -> str | None:
        """Expose the active poster URL as the sensor's entity_picture."""
        return self._coordinator.data.poster_url

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return full normalized cinema poster metadata."""
        return self._coordinator.data.as_attributes()
