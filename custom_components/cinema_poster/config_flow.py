"""Config flow and options flow for the Cinema Poster integration."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector

from .const import (
    CONF_FALLBACK_INTERVAL,
    CONF_FALLBACK_POSTERS,
    CONF_IDLE_TIMEOUT,
    CONF_INCLUDE_PAUSED,
    CONF_MARQUEE_IDLE,
    CONF_MARQUEE_PAUSED,
    CONF_MARQUEE_PLAYING,
    CONF_MEDIA_PLAYERS,
    CONF_NAME,
    DEFAULT_FALLBACK_INTERVAL,
    DEFAULT_FALLBACK_POSTERS,
    DEFAULT_IDLE_TIMEOUT,
    DEFAULT_INCLUDE_PAUSED,
    DEFAULT_MARQUEE_IDLE,
    DEFAULT_MARQUEE_PAUSED,
    DEFAULT_MARQUEE_PLAYING,
    DEFAULT_NAME,
    DOMAIN,
)


def _build_schema(defaults: dict[str, Any], include_name: bool = True) -> vol.Schema:
    """Build the voluptuous schema for config and options steps."""
    fields: dict[Any, Any] = {}

    if include_name:
        fields[vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME))] = (
            selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.TEXT)
            )
        )

    fields[
        vol.Required(
            CONF_MEDIA_PLAYERS,
            default=defaults.get(CONF_MEDIA_PLAYERS, []),
        )
    ] = selector.EntitySelector(
        selector.EntitySelectorConfig(domain="media_player", multiple=True)
    )

    fields[
        vol.Optional(
            CONF_MARQUEE_PLAYING,
            default=defaults.get(CONF_MARQUEE_PLAYING, DEFAULT_MARQUEE_PLAYING),
        )
    ] = selector.TextSelector(
        selector.TextSelectorConfig(type=selector.TextSelectorType.TEXT)
    )

    fields[
        vol.Optional(
            CONF_MARQUEE_PAUSED,
            default=defaults.get(CONF_MARQUEE_PAUSED, DEFAULT_MARQUEE_PAUSED),
        )
    ] = selector.TextSelector(
        selector.TextSelectorConfig(type=selector.TextSelectorType.TEXT)
    )

    fields[
        vol.Optional(
            CONF_MARQUEE_IDLE,
            default=defaults.get(CONF_MARQUEE_IDLE, DEFAULT_MARQUEE_IDLE),
        )
    ] = selector.TextSelector(
        selector.TextSelectorConfig(type=selector.TextSelectorType.TEXT)
    )

    fields[
        vol.Optional(
            CONF_INCLUDE_PAUSED,
            default=defaults.get(CONF_INCLUDE_PAUSED, DEFAULT_INCLUDE_PAUSED),
        )
    ] = selector.BooleanSelector()

    fields[
        vol.Optional(
            CONF_IDLE_TIMEOUT,
            default=defaults.get(CONF_IDLE_TIMEOUT, DEFAULT_IDLE_TIMEOUT),
        )
    ] = selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=0,
            max=300,
            step=5,
            unit_of_measurement="seconds",
            mode=selector.NumberSelectorMode.BOX,
        )
    )

    fields[
        vol.Optional(
            CONF_FALLBACK_INTERVAL,
            default=defaults.get(CONF_FALLBACK_INTERVAL, DEFAULT_FALLBACK_INTERVAL),
        )
    ] = selector.NumberSelector(
        selector.NumberSelectorConfig(
            min=5,
            max=3600,
            step=5,
            unit_of_measurement="seconds",
            mode=selector.NumberSelectorMode.BOX,
        )
    )

    fields[
        vol.Optional(
            CONF_FALLBACK_POSTERS,
            default=defaults.get(CONF_FALLBACK_POSTERS, DEFAULT_FALLBACK_POSTERS),
        )
    ] = selector.TextSelector(
        selector.TextSelectorConfig(
            type=selector.TextSelectorType.TEXT,
            multiline=True,
        )
    )

    return vol.Schema(fields)


class CinemaPosterConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Cinema Poster."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial setup step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            players = user_input.get(CONF_MEDIA_PLAYERS, [])
            if not players:
                errors[CONF_MEDIA_PLAYERS] = "no_media_players"
            else:
                title = (user_input.get(CONF_NAME) or DEFAULT_NAME).strip()
                user_input[CONF_NAME] = title
                return self.async_create_entry(title=title, data=user_input)

        return self.async_show_form(
            step_id="user",
            data_schema=_build_schema(user_input or {}, include_name=True),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> CinemaPosterOptionsFlow:
        """Create the options flow."""
        return CinemaPosterOptionsFlow()


class CinemaPosterOptionsFlow(config_entries.OptionsFlow):
    """Handle Cinema Poster options updates."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage the Cinema Poster options."""
        errors: dict[str, str] = {}
        current = {**self.config_entry.data, **self.config_entry.options}

        if user_input is not None:
            players = user_input.get(CONF_MEDIA_PLAYERS, [])
            if not players:
                errors[CONF_MEDIA_PLAYERS] = "no_media_players"
            else:
                return self.async_create_entry(title="", data=user_input)

        return self.async_show_form(
            step_id="init",
            data_schema=_build_schema(user_input or current, include_name=False),
            errors=errors,
        )
