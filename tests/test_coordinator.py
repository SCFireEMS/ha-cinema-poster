"""Tests for CinemaPosterCoordinator and fallback poster parsing."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import sys
import types
import unittest
from typing import Any


def _install_ha_stubs_if_needed() -> None:
    """Install lightweight Home Assistant stubs when HA core is not installed."""
    if "aiohttp" not in sys.modules:
        aiohttp = types.ModuleType("aiohttp")

        class ClientError(Exception):
            pass

        class ClientTimeout:
            def __init__(self, total: float | None = None) -> None:
                self.total = total

        class ClientSession:
            pass

        aiohttp.ClientError = ClientError  # type: ignore[attr-defined]
        aiohttp.ClientTimeout = ClientTimeout  # type: ignore[attr-defined]
        aiohttp.ClientSession = ClientSession  # type: ignore[attr-defined]
        sys.modules["aiohttp"] = aiohttp

    if "voluptuous" not in sys.modules:
        vol = types.ModuleType("voluptuous")
        vol.Schema = lambda x: x  # type: ignore[attr-defined]
        vol.Required = lambda k, default=None: k  # type: ignore[attr-defined]
        vol.Optional = lambda k, default=None: k  # type: ignore[attr-defined]
        vol.Coerce = lambda t: t  # type: ignore[attr-defined]
        vol.All = lambda *args: args  # type: ignore[attr-defined]
        vol.Range = lambda **kwargs: kwargs  # type: ignore[attr-defined]
        sys.modules["voluptuous"] = vol

    if "homeassistant" in sys.modules:
        return

    ha = types.ModuleType("homeassistant")
    components = types.ModuleType("homeassistant.components")
    components_frontend = types.ModuleType("homeassistant.components.frontend")
    components_ws = types.ModuleType("homeassistant.components.websocket_api")
    config_entries = types.ModuleType("homeassistant.config_entries")
    core = types.ModuleType("homeassistant.core")
    helpers = types.ModuleType("homeassistant.helpers")
    helpers_aiohttp = types.ModuleType("homeassistant.helpers.aiohttp_client")
    helpers_cv = types.ModuleType("homeassistant.helpers.config_validation")
    helpers_event = types.ModuleType("homeassistant.helpers.event")
    util = types.ModuleType("homeassistant.util")
    util_dt = types.ModuleType("homeassistant.util.dt")

    class ConfigEntry:
        def __init__(
            self,
            entry_id: str = "test_entry",
            data: dict[str, Any] | None = None,
            options: dict[str, Any] | None = None,
        ) -> None:
            self.entry_id = entry_id
            self.data = data or {}
            self.options = options or {}

    @dataclass
    class State:
        entity_id: str
        state: str
        attributes: dict[str, Any] = field(default_factory=dict)

    class StatesStore:
        def __init__(self, states: dict[str, State] | None = None) -> None:
            self._states = states or {}

        def get(self, entity_id: str) -> State | None:
            return self._states.get(entity_id)

        def set(self, entity_id: str, state: str, attributes: dict[str, Any] | None = None) -> None:
            self._states[entity_id] = State(entity_id, state, attributes or {})

    class HomeAssistant:
        def __init__(self) -> None:
            self.states = StatesStore()
            self.data: dict[str, Any] = {}

    class Event:
        pass

    def callback(func):  # type: ignore[no-untyped-def]
        return func

    def _noop_unsub() -> None:
        return None

    def async_track_state_change_event(_hass, _entity_ids, _action):  # type: ignore[no-untyped-def]
        return _noop_unsub

    def async_track_time_interval(_hass, _action, _interval):  # type: ignore[no-untyped-def]
        return _noop_unsub

    def async_call_later(_hass, _delay, _action):  # type: ignore[no-untyped-def]
        return _noop_unsub

    def utcnow() -> datetime:
        return datetime.now(timezone.utc)

    class ServiceCall:
        def __init__(self, data: dict[str, Any] | None = None) -> None:
            self.data = data or {}

    def add_extra_js_url(_hass, _url) -> None:  # type: ignore[no-untyped-def]
        return None

    components_frontend.add_extra_js_url = add_extra_js_url  # type: ignore[attr-defined]
    components_ws.ActiveConnection = Any  # type: ignore[attr-defined]
    components_ws.websocket_command = lambda _schema: (lambda f: f)  # type: ignore[attr-defined]
    components_ws.async_response = lambda f: f  # type: ignore[attr-defined]
    components_ws.async_register_command = lambda _hass, _cmd: None  # type: ignore[attr-defined]
    components.websocket_api = components_ws  # type: ignore[attr-defined]
    config_entries.ConfigEntry = ConfigEntry  # type: ignore[attr-defined]
    core.CALLBACK_TYPE = Any  # type: ignore[attr-defined]
    core.Event = Event  # type: ignore[attr-defined]
    core.HomeAssistant = HomeAssistant  # type: ignore[attr-defined]
    core.ServiceCall = ServiceCall  # type: ignore[attr-defined]
    core.State = State  # type: ignore[attr-defined]
    core.callback = callback  # type: ignore[attr-defined]
    helpers_aiohttp.async_get_clientsession = lambda _hass: None  # type: ignore[attr-defined]
    helpers_cv.entity_id = str  # type: ignore[attr-defined]
    helpers_cv.string = str  # type: ignore[attr-defined]
    helpers.config_validation = helpers_cv  # type: ignore[attr-defined]
    helpers_event.async_call_later = async_call_later  # type: ignore[attr-defined]
    helpers_event.async_track_state_change_event = async_track_state_change_event  # type: ignore[attr-defined]
    helpers_event.async_track_time_interval = async_track_time_interval  # type: ignore[attr-defined]
    util_dt.utcnow = utcnow  # type: ignore[attr-defined]
    util.dt = util_dt  # type: ignore[attr-defined]

    sys.modules["homeassistant"] = ha
    sys.modules["homeassistant.components"] = components
    sys.modules["homeassistant.components.frontend"] = components_frontend
    sys.modules["homeassistant.components.websocket_api"] = components_ws
    sys.modules["homeassistant.config_entries"] = config_entries
    sys.modules["homeassistant.core"] = core
    sys.modules["homeassistant.helpers"] = helpers
    sys.modules["homeassistant.helpers.aiohttp_client"] = helpers_aiohttp
    sys.modules["homeassistant.helpers.config_validation"] = helpers_cv
    sys.modules["homeassistant.helpers.event"] = helpers_event
    sys.modules["homeassistant.util"] = util
    sys.modules["homeassistant.util.dt"] = util_dt


_install_ha_stubs_if_needed()

from homeassistant.config_entries import ConfigEntry  # noqa: E402
from homeassistant.core import HomeAssistant  # noqa: E402

from custom_components.cinema_poster.const import (  # noqa: E402
    CONF_FALLBACK_POSTERS,
    CONF_IDLE_TIMEOUT,
    CONF_INCLUDE_PAUSED,
    CONF_MEDIA_PLAYERS,
    MODE_IDLE,
    MODE_PAUSED,
    MODE_PLAYING,
)
from custom_components.cinema_poster.coordinator import (  # noqa: E402
    CinemaPosterCoordinator,
    parse_fallback_posters,
)


class TestFallbackPosterParser(unittest.TestCase):
    """Verify fallback poster text parsing."""

    def test_parses_urls_and_piped_lines(self) -> None:
        raw = """
        # Comment line should be ignored
        /local/posters/dune_part_two.jpg
        Arrival | 2016 Sci-Fi Classic | /local/posters/arrival.jpg | COMING FRIDAY
        Blade Runner 2049 | /local/posters/br2049.jpg
        """
        parsed = parse_fallback_posters(raw)
        self.assertEqual(len(parsed), 3)
        self.assertEqual(parsed[0]["title"], "Dune Part Two")
        self.assertEqual(parsed[0]["image_url"], "/local/posters/dune_part_two.jpg")
        self.assertEqual(parsed[1]["title"], "Arrival")
        self.assertEqual(parsed[1]["subtitle"], "2016 Sci-Fi Classic")
        self.assertEqual(parsed[1]["image_url"], "/local/posters/arrival.jpg")
        self.assertEqual(parsed[1]["tagline"], "COMING FRIDAY")
        self.assertEqual(parsed[2]["title"], "Blade Runner 2049")
        self.assertEqual(parsed[2]["image_url"], "/local/posters/br2049.jpg")

    def test_parses_movie_names_for_tmdb_lookup(self) -> None:
        raw = """
        Dune: Part Two
        Interstellar (2014) | Friday Night Feature
        """
        parsed = parse_fallback_posters(raw)
        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0]["title"], "Dune: Part Two")
        self.assertEqual(parsed[0]["tmdb_query"], "Dune: Part Two")
        self.assertEqual(parsed[0]["image_url"], "")
        self.assertEqual(parsed[1]["title"], "Interstellar")
        self.assertEqual(parsed[1]["subtitle"], "Friday Night Feature")
        self.assertEqual(parsed[1]["tmdb_query"], "Interstellar (2014)")
        self.assertEqual(parsed[1]["image_url"], "")


class TestCinemaPosterCoordinator(unittest.TestCase):
    """Verify priority selection, metadata normalization, and overrides."""

    def setUp(self) -> None:
        self.hass = HomeAssistant()
        self.entry = ConfigEntry(
            entry_id="entry_1",
            data={
                CONF_MEDIA_PLAYERS: [
                    "media_player.theater",
                    "media_player.living_room",
                ],
                CONF_IDLE_TIMEOUT: 0,
                CONF_INCLUDE_PAUSED: True,
                CONF_FALLBACK_POSTERS: "Dune | Coming Soon | /local/posters/dune.jpg\nInterstellar | Revival Screening | /local/posters/interstellar.jpg",
            },
        )
        self.coordinator = CinemaPosterCoordinator(self.hass, self.entry)

    def test_priority_playing_beats_paused(self) -> None:
        self.hass.states.set(
            "media_player.theater",
            "paused",
            {
                "friendly_name": "Theater",
                "media_title": "Inception",
                "media_content_type": "movie",
                "entity_picture": "/api/media_player_proxy/theater",
            },
        )
        self.hass.states.set(
            "media_player.living_room",
            "playing",
            {
                "friendly_name": "Living Room",
                "media_title": "The Last Signal",
                "media_series_title": "Midnight Frequency",
                "media_season": 2,
                "media_episode": 7,
                "media_content_type": "episode",
                "app_name": "Plex",
                "video_resolution": "4k",
                "entity_picture": "/api/media_player_proxy/living_room",
            },
        )

        self.coordinator.async_recompute()

        self.assertEqual(self.coordinator.data.mode, MODE_PLAYING)
        self.assertEqual(self.coordinator.data.player_entity_id, "media_player.living_room")
        self.assertEqual(self.coordinator.data.title, "Midnight Frequency")
        self.assertEqual(self.coordinator.data.subtitle, "S02 · E07 — The Last Signal")
        self.assertIn("EPISODE", self.coordinator.data.badges)
        self.assertIn("PLEX", self.coordinator.data.badges)
        self.assertIn("4K UHD", self.coordinator.data.badges)
        self.assertEqual(len(self.coordinator.data.active_players), 2)

    def test_manual_player_pin_and_auto_release(self) -> None:
        self.hass.states.set(
            "media_player.theater",
            "playing",
            {"friendly_name": "Theater", "media_title": "Movie A"},
        )
        self.hass.states.set(
            "media_player.living_room",
            "playing",
            {"friendly_name": "Living Room", "media_title": "Movie B"},
        )

        self.coordinator.async_select_player("media_player.living_room")
        self.assertEqual(self.coordinator.data.player_entity_id, "media_player.living_room")
        self.assertEqual(self.coordinator.data.title, "Movie B")

        # When pinned player stops, priority returns to Theater
        self.hass.states.set("media_player.living_room", "idle", {})
        self.coordinator.async_recompute()
        self.assertEqual(self.coordinator.data.player_entity_id, "media_player.theater")
        self.assertIsNone(self.coordinator.data.pinned_player)

    def test_idle_mode_rotates_fallback_posters(self) -> None:
        self.hass.states.set("media_player.theater", "idle", {})
        self.hass.states.set("media_player.living_room", "off", {})

        self.coordinator.async_recompute()
        self.assertEqual(self.coordinator.data.mode, MODE_IDLE)
        self.assertEqual(self.coordinator.data.title, "Dune")
        self.assertEqual(self.coordinator.data.poster_url, "/local/posters/dune.jpg")

        self.coordinator.async_next_fallback()
        self.assertEqual(self.coordinator.data.title, "Interstellar")
        self.assertEqual(self.coordinator.data.poster_url, "/local/posters/interstellar.jpg")

    def test_paused_display_when_only_paused(self) -> None:
        self.hass.states.set(
            "media_player.theater",
            "paused",
            {"friendly_name": "Theater", "media_title": "Interstellar"},
        )
        self.coordinator.async_recompute()
        self.assertEqual(self.coordinator.data.mode, MODE_PAUSED)
        self.assertEqual(self.coordinator.data.marquee_text, "INTERMISSION")


if __name__ == "__main__":
    unittest.main()
