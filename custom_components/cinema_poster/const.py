"""Constants for the Cinema Poster integration."""

from __future__ import annotations

DOMAIN = "cinema_poster"
VERSION = "1.3.0"

PLATFORMS = ["sensor"]

# Frontend static assets
FRONTEND_URL_BASE = "/cinema_poster"
FRONTEND_SCRIPT_NAME = "cinema-poster-card.js"
FRONTEND_SCRIPT_URL = f"{FRONTEND_URL_BASE}/{FRONTEND_SCRIPT_NAME}"

# Configuration keys
CONF_NAME = "name"
CONF_MEDIA_PLAYERS = "media_players"
CONF_MARQUEE_PLAYING = "marquee_playing"
CONF_MARQUEE_PAUSED = "marquee_paused"
CONF_MARQUEE_IDLE = "marquee_idle"
CONF_FALLBACK_POSTERS = "fallback_posters"
CONF_FALLBACK_INTERVAL = "fallback_interval"
CONF_IDLE_TIMEOUT = "idle_timeout"
CONF_INCLUDE_PAUSED = "include_paused"
CONF_TMDB_API_KEY = "tmdb_api_key"
CONF_TMDB_POSTER_MODE = "tmdb_poster_mode"
CONF_TMDB_COMING_SOON = "tmdb_coming_soon"
CONF_TMDB_LANGUAGE = "tmdb_language"

# Defaults
DEFAULT_NAME = "Cinema Poster"
DEFAULT_MARQUEE_PLAYING = "NOW SHOWING"
DEFAULT_MARQUEE_PAUSED = "INTERMISSION"
DEFAULT_MARQUEE_IDLE = "COMING SOON"
DEFAULT_FALLBACK_INTERVAL = 30
DEFAULT_IDLE_TIMEOUT = 15
DEFAULT_INCLUDE_PAUSED = True
DEFAULT_FALLBACK_POSTERS = ""
DEFAULT_TMDB_API_KEY = ""
DEFAULT_TMDB_POSTER_MODE = "prefer_tmdb"
DEFAULT_TMDB_COMING_SOON = True
DEFAULT_TMDB_LANGUAGE = "en-US"

# TMDB poster modes
TMDB_MODE_PREFER = "prefer_tmdb"
TMDB_MODE_FALLBACK = "fallback_only"
TMDB_MODE_DISABLED = "disabled"

TMDB_API_BASE = "https://api.themoviedb.org/3"
TMDB_IMAGE_BASE = "https://image.tmdb.org/t/p"
TMDB_POSTER_SIZE = "w780"
TMDB_BACKDROP_SIZE = "w1280"

# Playback modes
MODE_PLAYING = "playing"
MODE_PAUSED = "paused"
MODE_IDLE = "idle"

# Media player states considered active
PLAYING_STATES = {"playing", "buffering"}
PAUSED_STATES = {"paused"}

# Services
SERVICE_SELECT_PLAYER = "select_player"
SERVICE_CLEAR_OVERRIDE = "clear_override"
SERVICE_NEXT_FALLBACK = "next_fallback"
SERVICE_REFRESH = "refresh"

ATTR_ENTRY_ID = "entry_id"
ATTR_PLAYER_ENTITY_ID = "entity_id"

# Built-in fallback poster slides when user has not configured custom fallback posters
BUILTIN_FALLBACK_POSTERS: list[dict[str, str]] = [
    {
        "title": "FEATURE PRESENTATION",
        "subtitle": "Waiting for the next showing",
        "image_url": "",
        "tagline": "START PLAYBACK ON ANY MEDIA PLAYER",
        "accent": "gold",
    },
    {
        "title": "COMING SOON",
        "subtitle": "Matinee & Evening Showings",
        "image_url": "",
        "tagline": "HOME THEATER LIGHTBOX",
        "accent": "crimson",
    },
    {
        "title": "NOW IN THEATERS",
        "subtitle": "Lights down · Sound up",
        "image_url": "",
        "tagline": "ADD CUSTOM POSTERS IN INTEGRATION OPTIONS",
        "accent": "amber",
    },
]
