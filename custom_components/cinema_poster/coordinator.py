"""State coordinator for the Cinema Poster integration."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
import re
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, State, callback
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util

from .const import (
    BUILTIN_FALLBACK_POSTERS,
    CONF_FALLBACK_INTERVAL,
    CONF_FALLBACK_POSTERS,
    CONF_IDLE_TIMEOUT,
    CONF_INCLUDE_PAUSED,
    CONF_MARQUEE_IDLE,
    CONF_MARQUEE_PAUSED,
    CONF_MARQUEE_PLAYING,
    CONF_MEDIA_PLAYERS,
    CONF_NAME,
    CONF_TMDB_COMING_SOON,
    CONF_TMDB_POSTER_MODE,
    DEFAULT_FALLBACK_INTERVAL,
    DEFAULT_FALLBACK_POSTERS,
    DEFAULT_IDLE_TIMEOUT,
    DEFAULT_INCLUDE_PAUSED,
    DEFAULT_MARQUEE_IDLE,
    DEFAULT_MARQUEE_PAUSED,
    DEFAULT_MARQUEE_PLAYING,
    DEFAULT_NAME,
    DEFAULT_TMDB_COMING_SOON,
    DEFAULT_TMDB_POSTER_MODE,
    MODE_IDLE,
    MODE_PAUSED,
    MODE_PLAYING,
    PAUSED_STATES,
    PLAYING_STATES,
    TMDB_MODE_DISABLED,
    TMDB_MODE_FALLBACK,
    TMDB_MODE_PREFER,
)
from .tmdb import TMDBClient, TMDBMetadata, clean_media_title

_LOGGER = logging.getLogger(__name__)

_BADGE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(4k|2160p|uhd)\b", re.IGNORECASE), "4K UHD"),
    (re.compile(r"\b(1080p|fhd)\b", re.IGNORECASE), "1080P"),
    (re.compile(r"\b(dolby[\s._-]*vision|dovi|\bdv\b)\b", re.IGNORECASE), "DOLBY VISION"),
    (re.compile(r"\b(hdr10\+|hdr10|hdr)\b", re.IGNORECASE), "HDR"),
    (re.compile(r"\b(atmos|truehd)\b", re.IGNORECASE), "DOLBY ATMOS"),
    (re.compile(r"\b(dts[\s._-]*x|dts[\s._-]*hd)\b", re.IGNORECASE), "DTS:X"),
    (re.compile(r"\b(5\.1|7\.1)\b", re.IGNORECASE), "SURROUND"),
]

_CONTENT_TYPE_LABELS: dict[str, str] = {
    "movie": "FEATURE FILM",
    "video": "FEATURE FILM",
    "tvshow": "SERIES",
    "episode": "EPISODE",
    "season": "SERIES",
    "music": "SOUNDTRACK",
    "track": "SOUNDTRACK",
    "channel": "LIVE TV",
    "playlist": "PLAYLIST",
}


def parse_fallback_posters(raw: str | list[Any] | None) -> list[dict[str, str]]:
    """Parse user-configured fallback poster definitions.

    Supports either a newline-delimited string or a list of dicts/strings.
    Each line may be:
      - A movie or show name (resolved via TMDB): `Dune: Part Two` or `Interstellar (2014)`
      - A movie name with custom subtitle: `Arrival | Friday Night Feature`
      - An image URL or `/local/...` path: `/local/posters/dune.jpg`
      - Pipe-delimited fields: `Title | Subtitle | Image URL`
      - Or 4 pipe-delimited fields: `Title | Subtitle | Image URL | Tagline`
    """
    if not raw:
        return []

    items: list[dict[str, str]] = []

    if isinstance(raw, list):
        for entry in raw:
            if isinstance(entry, dict):
                image_url = str(entry.get("image_url", "")).strip()
                title = str(entry.get("title", "")).strip()
                subtitle = str(entry.get("subtitle", "")).strip()
                tagline = str(entry.get("tagline", "")).strip()
                tmdb_query = str(entry.get("tmdb_query", "")).strip()
                if not image_url and title and not tmdb_query:
                    tmdb_query = title
                if image_url or title:
                    items.append(
                        {
                            "title": title or _title_from_url(image_url),
                            "subtitle": subtitle,
                            "image_url": image_url,
                            "tagline": tagline,
                            "accent": str(entry.get("accent", "gold")).strip() or "gold",
                            "tmdb_query": tmdb_query,
                        }
                    )
            elif isinstance(entry, str) and entry.strip():
                parsed = _parse_poster_line(entry.strip())
                if parsed:
                    items.append(parsed)
        return items

    for raw_line in str(raw).splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parsed = _parse_poster_line(line)
        if parsed:
            items.append(parsed)

    return items


def _parse_poster_line(line: str) -> dict[str, str] | None:
    """Parse a single fallback poster line (movie name, URL, or pipe-delimited)."""
    parts = [part.strip() for part in line.split("|")]
    if len(parts) == 1:
        entry = parts[0]
        if not entry:
            return None
        if _looks_like_url(entry):
            return {
                "title": _title_from_url(entry),
                "subtitle": "Coming Soon",
                "image_url": entry,
                "tagline": "",
                "accent": "gold",
                "tmdb_query": "",
            }
        # Plain movie/show name to look up on TMDB
        cleaned_title, parsed_year = clean_media_title(entry)
        display_title = cleaned_title or entry
        return {
            "title": display_title,
            "subtitle": f"Coming Soon · {parsed_year}" if parsed_year else "Coming Soon",
            "image_url": "",
            "tagline": "",
            "accent": "gold",
            "tmdb_query": entry,
        }

    if len(parts) == 2:
        # Either "Title | URL" or "Movie Name | Custom Subtitle"
        if _looks_like_url(parts[1]):
            return {
                "title": parts[0] or _title_from_url(parts[1]),
                "subtitle": "",
                "image_url": parts[1],
                "tagline": "",
                "accent": "gold",
                "tmdb_query": "",
            }
        cleaned_title, _year = clean_media_title(parts[0])
        return {
            "title": cleaned_title or parts[0],
            "subtitle": parts[1],
            "image_url": "",
            "tagline": "",
            "accent": "gold",
            "tmdb_query": parts[0],
        }

    title = parts[0]
    subtitle = parts[1]
    image_url = parts[2]
    tagline = parts[3] if len(parts) >= 4 else ""
    if not title and not image_url:
        return None
    cleaned_title, _year = clean_media_title(title) if title and not image_url else (title, None)
    return {
        "title": (cleaned_title or title) if title else _title_from_url(image_url),
        "subtitle": subtitle,
        "image_url": image_url,
        "tagline": tagline,
        "accent": "gold",
        "tmdb_query": title if (title and not image_url) else "",
    }


def _looks_like_url(value: str) -> bool:
    """Return True if a string looks like an HTTP URL or local HA path."""
    lowered = value.lower()
    return (
        lowered.startswith("http://")
        or lowered.startswith("https://")
        or lowered.startswith("/local/")
        or lowered.startswith("/api/")
        or lowered.startswith("/cinema_poster/")
        or lowered.startswith("data:image/")
    )


def _title_from_url(url: str) -> str:
    """Derive a human-readable poster title from a filename or URL."""
    if not url:
        return "Coming Soon"
    cleaned = url.split("?", 1)[0].rstrip("/")
    filename = cleaned.rsplit("/", 1)[-1]
    stem = filename.rsplit(".", 1)[0] if "." in filename else filename
    words = re.sub(r"[_\-]+", " ", stem).strip()
    return words.title() if words else "Coming Soon"


def _format_episode_label(season: Any, episode: Any) -> str | None:
    """Format season and episode numbers into a concise badge string."""
    parts: list[str] = []
    if season is not None and str(season).strip() != "":
        s_str = str(season).strip()
        parts.append(f"S{int(s_str):02d}" if s_str.isdigit() else f"S{s_str}")
    if episode is not None and str(episode).strip() != "":
        e_str = str(episode).strip()
        parts.append(f"E{int(e_str):02d}" if e_str.isdigit() else f"E{e_str}")
    return " · ".join(parts) if parts else None


def _extract_badges(attrs: dict[str, Any], content_type: str | None) -> list[str]:
    """Derive crisp theatrical spec badges from media_player attributes."""
    badges: list[str] = []

    if content_type:
        ct_label = _CONTENT_TYPE_LABELS.get(content_type.lower())
        if ct_label:
            badges.append(ct_label)

    app_name = attrs.get("app_name")
    if app_name and isinstance(app_name, str) and app_name.strip():
        app_upper = app_name.strip().upper()
        if app_upper not in badges:
            badges.append(app_upper)

    # Inspect common extra metadata fields from Plex, Jellyfin, Kodi, Apple TV, etc.
    hint_sources: list[str] = []
    for key in (
        "video_resolution",
        "media_video_resolution",
        "video_codec",
        "audio_codec",
        "audio_channels",
        "media_content_id",
        "media_title",
        "source",
    ):
        val = attrs.get(key)
        if val is not None:
            hint_sources.append(str(val))

    if attrs.get("is_hdr") is True:
        hint_sources.append("HDR")

    combined_hints = " ".join(hint_sources)
    for pattern, label in _BADGE_PATTERNS:
        if pattern.search(combined_hints) and label not in badges:
            badges.append(label)

    return badges[:5]


def _serialize_timestamp(value: Any) -> str | None:
    """Serialize a datetime or ISO string to an ISO-8601 string."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


@dataclass
class CinemaPosterData:
    """Normalized snapshot exposed by the Cinema Poster sensor."""

    mode: str = MODE_IDLE
    marquee_text: str = DEFAULT_MARQUEE_IDLE
    title: str = ""
    subtitle: str = ""
    tagline: str = ""
    poster_url: str | None = None
    poster_source: str = "media_player"
    backdrop_url: str | None = None
    release_year: str | None = None
    rating: float | None = None
    runtime: str | None = None
    genres: list[str] = field(default_factory=list)
    tmdb_id: int | None = None
    content_type: str | None = None
    series_title: str | None = None
    season: Any = None
    episode: Any = None
    episode_label: str | None = None
    artist: str | None = None
    album: str | None = None
    app_name: str | None = None
    player_entity_id: str | None = None
    player_name: str | None = None
    player_state: str | None = None
    duration: float | None = None
    position: float | None = None
    position_updated_at: str | None = None
    badges: list[str] = field(default_factory=list)
    active_players: list[dict[str, Any]] = field(default_factory=list)
    pinned_player: str | None = None
    fallback_index: int = 0
    fallback_count: int = 0
    fallback_accent: str = "gold"
    is_grace_period: bool = False
    entry_id: str = ""
    configured_players: list[str] = field(default_factory=list)

    def as_attributes(self) -> dict[str, Any]:
        """Return sensor extra_state_attributes dictionary."""
        return {
            "mode": self.mode,
            "marquee_text": self.marquee_text,
            "title": self.title,
            "subtitle": self.subtitle,
            "tagline": self.tagline,
            "poster_url": self.poster_url,
            "poster_source": self.poster_source,
            "backdrop_url": self.backdrop_url,
            "release_year": self.release_year,
            "rating": self.rating,
            "runtime": self.runtime,
            "genres": self.genres,
            "tmdb_id": self.tmdb_id,
            "content_type": self.content_type,
            "series_title": self.series_title,
            "season": self.season,
            "episode": self.episode,
            "episode_label": self.episode_label,
            "artist": self.artist,
            "album": self.album,
            "app_name": self.app_name,
            "player_entity_id": self.player_entity_id,
            "player_name": self.player_name,
            "player_state": self.player_state,
            "media_duration": self.duration,
            "media_position": self.position,
            "media_position_updated_at": self.position_updated_at,
            "badges": self.badges,
            "active_players": self.active_players,
            "pinned_player": self.pinned_player,
            "fallback_index": self.fallback_index,
            "fallback_count": self.fallback_count,
            "fallback_accent": self.fallback_accent,
            "is_grace_period": self.is_grace_period,
            "entry_id": self.entry_id,
            "configured_players": self.configured_players,
        }


class CinemaPosterCoordinator:
    """Tracks multiple media_player entities and drives the Cinema Poster state."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        tmdb_client: TMDBClient | None = None,
    ) -> None:
        """Initialize the coordinator."""
        self.hass = hass
        self.entry = entry
        self.tmdb_client = tmdb_client
        self._listeners: list[Callable[[], None]] = []
        self._unsub_state: CALLBACK_TYPE | None = None
        self._unsub_fallback_timer: CALLBACK_TYPE | None = None
        self._unsub_idle_timer: CALLBACK_TYPE | None = None

        self._pinned_player: str | None = None
        self._fallback_index: int = 0
        self._last_active_snapshot: CinemaPosterData | None = None
        self._grace_until: datetime | None = None
        self._tmdb_results: dict[str, TMDBMetadata | None] = {}
        self._tmdb_inflight: set[str] = set()
        self._upcoming_loaded: bool = False

        # Merge entry.data and entry.options so OptionsFlow overrides take effect
        cfg = {**entry.data, **entry.options}
        self.name: str = cfg.get(CONF_NAME, DEFAULT_NAME)
        self.media_players: list[str] = list(cfg.get(CONF_MEDIA_PLAYERS, []))
        self.marquee_playing: str = cfg.get(CONF_MARQUEE_PLAYING, DEFAULT_MARQUEE_PLAYING)
        self.marquee_paused: str = cfg.get(CONF_MARQUEE_PAUSED, DEFAULT_MARQUEE_PAUSED)
        self.marquee_idle: str = cfg.get(CONF_MARQUEE_IDLE, DEFAULT_MARQUEE_IDLE)
        self.fallback_interval: int = int(
            cfg.get(CONF_FALLBACK_INTERVAL, DEFAULT_FALLBACK_INTERVAL)
        )
        self.idle_timeout: int = int(cfg.get(CONF_IDLE_TIMEOUT, DEFAULT_IDLE_TIMEOUT))
        self.include_paused: bool = bool(cfg.get(CONF_INCLUDE_PAUSED, DEFAULT_INCLUDE_PAUSED))
        self.tmdb_poster_mode: str = str(
            cfg.get(CONF_TMDB_POSTER_MODE, DEFAULT_TMDB_POSTER_MODE)
        )
        self.tmdb_coming_soon: bool = bool(
            cfg.get(CONF_TMDB_COMING_SOON, DEFAULT_TMDB_COMING_SOON)
        )

        parsed_fallbacks = parse_fallback_posters(
            cfg.get(CONF_FALLBACK_POSTERS, DEFAULT_FALLBACK_POSTERS)
        )
        self._has_custom_fallbacks: bool = bool(parsed_fallbacks)
        self.fallback_posters: list[dict[str, str]] = (
            parsed_fallbacks if parsed_fallbacks else list(BUILTIN_FALLBACK_POSTERS)
        )

        self.data: CinemaPosterData = CinemaPosterData(
            entry_id=entry.entry_id,
            configured_players=list(self.media_players),
        )

    @callback
    def async_add_listener(self, update_callback: Callable[[], None]) -> CALLBACK_TYPE:
        """Register a listener to be called whenever poster data changes."""
        self._listeners.append(update_callback)

        @callback
        def _remove_listener() -> None:
            if update_callback in self._listeners:
                self._listeners.remove(update_callback)

        return _remove_listener

    @callback
    def _async_notify_listeners(self) -> None:
        """Notify all registered entities that data changed."""
        for listener in list(self._listeners):
            listener()

    async def async_start(self) -> None:
        """Start tracking media players and fallback rotation."""
        if self.media_players:
            self._unsub_state = async_track_state_change_event(
                self.hass,
                self.media_players,
                self._handle_media_player_event,
            )

        if self.tmdb_client and self.tmdb_client.configured:
            if self._has_custom_fallbacks and any(
                item.get("tmdb_query") and not item.get("image_url")
                for item in self.fallback_posters
            ):
                self.hass.async_create_task(self._async_resolve_fallback_posters())
            elif self.tmdb_coming_soon and not self._has_custom_fallbacks:
                self.hass.async_create_task(self._async_refresh_upcoming_posters())

        if self.fallback_interval > 0:
            self._unsub_fallback_timer = async_track_time_interval(
                self.hass,
                self._handle_fallback_tick,
                timedelta(seconds=max(5, self.fallback_interval)),
            )

        self.async_recompute()

    async def _async_resolve_fallback_posters(self) -> None:
        """Resolve movie/show names listed in fallback_posters via TMDB."""
        if not self.tmdb_client or not self.tmdb_client.configured:
            return

        changed = False
        resolved: list[dict[str, str]] = []
        for item in self.fallback_posters:
            query = item.get("tmdb_query", "").strip()
            if not query or item.get("image_url"):
                resolved.append(item)
                continue

            meta = await self.tmdb_client.async_lookup_media(query)
            if meta and meta.poster_url:
                updated = dict(item)
                updated["title"] = meta.title or item.get("title", query)
                updated["image_url"] = meta.poster_url
                # Enrich default placeholder subtitle with release year/runtime/rating
                sub = item.get("subtitle", "")
                if not sub or sub.startswith("Coming Soon"):
                    meta_bits = [
                        b
                        for b in (
                            meta.release_year,
                            meta.runtime,
                            f"★ {meta.rating:.1f}" if meta.rating else None,
                        )
                        if b
                    ]
                    updated["subtitle"] = " · ".join(meta_bits) if meta_bits else "Coming Soon"
                if not updated.get("tagline") and meta.tagline:
                    updated["tagline"] = meta.tagline
                resolved.append(updated)
                changed = True
            else:
                resolved.append(item)

        if changed:
            self.fallback_posters = resolved
            if self.data.mode == MODE_IDLE:
                self.async_recompute()

    async def _async_refresh_upcoming_posters(self) -> None:
        """Populate Coming Soon slides from TMDB Upcoming Movies."""
        if (
            not self.tmdb_client
            or not self.tmdb_client.configured
            or not self.tmdb_coming_soon
            or self._has_custom_fallbacks
        ):
            return
        slides = await self.tmdb_client.async_get_upcoming_posters(limit=10)
        if slides:
            self.fallback_posters = slides
            self._upcoming_loaded = True
            if self._fallback_index >= len(self.fallback_posters):
                self._fallback_index = 0
            if self.data.mode == MODE_IDLE:
                self.async_recompute()

    def _tmdb_lookup_key(
        self, title: str | None, series_title: str | None, content_type: str | None
    ) -> str:
        """Build a stable lookup key for active playback metadata."""
        primary = (series_title or title or "").strip().lower()
        ct = (content_type or "").strip().lower()
        return f"{ct}:{primary}"

    def _maybe_schedule_tmdb_lookup(
        self,
        lookup_key: str,
        title: str | None,
        series_title: str | None,
        content_type: str | None,
    ) -> None:
        """Kick off an async TMDB lookup if enabled and not yet cached."""
        if (
            not self.tmdb_client
            or not self.tmdb_client.configured
            or self.tmdb_poster_mode == TMDB_MODE_DISABLED
        ):
            return
        if not (series_title or title):
            return
        if lookup_key in self._tmdb_results or lookup_key in self._tmdb_inflight:
            return
        if not hasattr(self.hass, "async_create_task"):
            return

        self._tmdb_inflight.add(lookup_key)
        self.hass.async_create_task(
            self._async_fetch_tmdb_for_key(lookup_key, title, series_title, content_type)
        )

    async def _async_fetch_tmdb_for_key(
        self,
        lookup_key: str,
        title: str | None,
        series_title: str | None,
        content_type: str | None,
    ) -> None:
        """Fetch TMDB metadata asynchronously and recompute sensor state."""
        try:
            assert self.tmdb_client is not None
            result = await self.tmdb_client.async_lookup_media(
                title,
                series_title=series_title,
                content_type=content_type,
            )
            self._tmdb_results[lookup_key] = result
        finally:
            self._tmdb_inflight.discard(lookup_key)

        self.async_recompute()

    @callback
    def async_stop(self) -> None:
        """Clean up subscriptions and timers."""
        if self._unsub_state is not None:
            self._unsub_state()
            self._unsub_state = None
        if self._unsub_fallback_timer is not None:
            self._unsub_fallback_timer()
            self._unsub_fallback_timer = None
        self._cancel_idle_timer()

    @callback
    def _cancel_idle_timer(self) -> None:
        """Cancel any pending idle grace-period timer."""
        if self._unsub_idle_timer is not None:
            self._unsub_idle_timer()
            self._unsub_idle_timer = None

    @callback
    def _handle_media_player_event(self, _event: Event) -> None:
        """Respond to a state or attribute update from a watched media_player."""
        self.async_recompute()

    @callback
    def _handle_fallback_tick(self, _now: datetime) -> None:
        """Advance the Coming Soon fallback poster when in idle mode."""
        if self.data.mode != MODE_IDLE or len(self.fallback_posters) <= 1:
            return
        self._fallback_index = (self._fallback_index + 1) % len(self.fallback_posters)
        self.async_recompute()

    @callback
    def _handle_idle_grace_expired(self, _now: datetime) -> None:
        """Transition from grace period into Coming Soon standby."""
        self._unsub_idle_timer = None
        self._grace_until = None
        self._last_active_snapshot = None
        self.async_recompute()

    @callback
    def async_select_player(self, entity_id: str) -> None:
        """Pin a specific media_player as the preferred poster source."""
        if entity_id not in self.media_players:
            _LOGGER.warning(
                "Ignoring select_player for '%s': not in configured media_players %s",
                entity_id,
                self.media_players,
            )
            return
        self._pinned_player = entity_id
        self.async_recompute()

    @callback
    def async_clear_override(self) -> None:
        """Clear any manually pinned media player."""
        self._pinned_player = None
        self.async_recompute()

    @callback
    def async_next_fallback(self) -> None:
        """Advance immediately to the next fallback poster."""
        if self.fallback_posters:
            self._fallback_index = (self._fallback_index + 1) % len(self.fallback_posters)
        self._grace_until = None
        self._last_active_snapshot = None
        self._cancel_idle_timer()
        self.async_recompute()

    @callback
    def async_recompute(self) -> None:
        """Re-evaluate all media players and compute the current CinemaPosterData."""
        active_states: list[State] = []
        playing_states: list[State] = []
        paused_states: list[State] = []

        for entity_id in self.media_players:
            state = self.hass.states.get(entity_id)
            if state is None:
                continue
            if state.state in PLAYING_STATES:
                playing_states.append(state)
                active_states.append(state)
            elif self.include_paused and state.state in PAUSED_STATES:
                paused_states.append(state)
                active_states.append(state)

        active_summaries = [self._summarize_player(st) for st in active_states]

        selected: State | None = None

        # 1. Honor pinned player if it is still active
        if self._pinned_player:
            for st in active_states:
                if st.entity_id == self._pinned_player:
                    selected = st
                    break
            if selected is None:
                # Pinned player went idle/unavailable; release pin automatically
                self._pinned_player = None

        # 2. Otherwise pick highest-priority playing player, then paused player
        if selected is None:
            if playing_states:
                selected = playing_states[0]
            elif paused_states:
                selected = paused_states[0]

        if selected is not None:
            self._cancel_idle_timer()
            self._grace_until = None
            snapshot = self._build_active_snapshot(selected, active_summaries)
            self._last_active_snapshot = snapshot
            self.data = snapshot
            self._async_notify_listeners()
            return

        # 3. No active player: apply idle_timeout grace period if we were just playing
        now = dt_util.utcnow()
        if self.idle_timeout > 0 and self._last_active_snapshot is not None:
            if self._grace_until is None:
                self._grace_until = now + timedelta(seconds=self.idle_timeout)
                self._cancel_idle_timer()
                self._unsub_idle_timer = async_call_later(
                    self.hass,
                    self.idle_timeout,
                    self._handle_idle_grace_expired,
                )
            if now < self._grace_until:
                grace = CinemaPosterData(
                    **{
                        **self._last_active_snapshot.__dict__,
                        "mode": MODE_PAUSED,
                        "marquee_text": self.marquee_paused,
                        "player_state": "paused",
                        "active_players": [],
                        "pinned_player": None,
                        "is_grace_period": True,
                    }
                )
                self.data = grace
                self._async_notify_listeners()
                return

        # 4. Standby / Coming Soon mode
        self._grace_until = None
        self._last_active_snapshot = None
        self.data = self._build_idle_snapshot()
        self._async_notify_listeners()

    def _summarize_player(self, state: State) -> dict[str, Any]:
        """Build a compact summary of an active player for switcher pills."""
        attrs = state.attributes
        return {
            "entity_id": state.entity_id,
            "name": attrs.get("friendly_name", state.entity_id),
            "state": state.state,
            "title": attrs.get("media_title") or attrs.get("app_name") or "",
            "app_name": attrs.get("app_name"),
        }

    def _build_active_snapshot(
        self, state: State, active_summaries: list[dict[str, Any]]
    ) -> CinemaPosterData:
        """Convert an active media_player State into a CinemaPosterData snapshot."""
        attrs = state.attributes
        is_playing = state.state in PLAYING_STATES
        mode = MODE_PLAYING if is_playing else MODE_PAUSED
        marquee = self.marquee_playing if is_playing else self.marquee_paused

        content_type = attrs.get("media_content_type")
        media_title = attrs.get("media_title")
        series_title = attrs.get("media_series_title")
        season = attrs.get("media_season")
        episode = attrs.get("media_episode")
        episode_label = _format_episode_label(season, episode)
        artist = attrs.get("media_artist")
        album = attrs.get("media_album_name")
        app_name = attrs.get("app_name")
        friendly_name = attrs.get("friendly_name", state.entity_id)

        # Build clean cinema headline & subtitle depending on movie vs TV vs music
        if series_title:
            title = str(series_title)
            sub_parts = [p for p in (episode_label, media_title) if p]
            subtitle = " — ".join(str(p) for p in sub_parts)
        elif media_title:
            title = str(media_title)
            if artist and album:
                subtitle = f"{artist} · {album}"
            elif artist:
                subtitle = str(artist)
            elif album:
                subtitle = str(album)
            else:
                subtitle = str(friendly_name)
        else:
            title = str(app_name or friendly_name)
            subtitle = str(friendly_name) if app_name else ""

        player_poster_url = attrs.get("entity_picture") or attrs.get("entity_picture_local")
        poster_url: str | None = str(player_poster_url) if player_poster_url else None
        poster_source = "media_player"
        tagline = ""
        backdrop_url: str | None = None
        release_year: str | None = None
        rating: float | None = None
        runtime: str | None = None
        genres: list[str] = []
        tmdb_id: int | None = None

        badges = _extract_badges(attrs, str(content_type) if content_type else None)

        # Enrich with TMDB theatrical poster & metadata when configured
        if (
            self.tmdb_client
            and self.tmdb_client.configured
            and self.tmdb_poster_mode != TMDB_MODE_DISABLED
        ):
            lookup_key = self._tmdb_lookup_key(
                str(media_title) if media_title else None,
                str(series_title) if series_title else None,
                str(content_type) if content_type else None,
            )
            if lookup_key in self._tmdb_results:
                meta = self._tmdb_results[lookup_key]
                if meta is not None:
                    use_tmdb_poster = bool(meta.poster_url) and (
                        self.tmdb_poster_mode == TMDB_MODE_PREFER
                        or (self.tmdb_poster_mode == TMDB_MODE_FALLBACK and not poster_url)
                    )
                    if use_tmdb_poster:
                        poster_url = meta.poster_url
                        poster_source = "tmdb"
                    tagline = meta.tagline
                    backdrop_url = meta.backdrop_url
                    release_year = meta.release_year
                    rating = meta.rating
                    runtime = meta.runtime
                    genres = list(meta.genres or [])
                    tmdb_id = meta.tmdb_id

                    for extra_badge in (
                        release_year,
                        f"★ {rating:.1f}" if rating else None,
                        runtime,
                    ):
                        if extra_badge and extra_badge not in badges:
                            badges.append(extra_badge)
            else:
                self._maybe_schedule_tmdb_lookup(
                    lookup_key,
                    str(media_title) if media_title else None,
                    str(series_title) if series_title else None,
                    str(content_type) if content_type else None,
                )

        duration = attrs.get("media_duration")
        position = attrs.get("media_position")
        try:
            duration_val = float(duration) if duration is not None else None
        except (TypeError, ValueError):
            duration_val = None
        try:
            position_val = float(position) if position is not None else None
        except (TypeError, ValueError):
            position_val = None

        return CinemaPosterData(
            mode=mode,
            marquee_text=marquee,
            title=title,
            subtitle=subtitle,
            tagline=tagline,
            poster_url=poster_url,
            poster_source=poster_source,
            backdrop_url=backdrop_url,
            release_year=release_year,
            rating=rating,
            runtime=runtime,
            genres=genres,
            tmdb_id=tmdb_id,
            content_type=str(content_type) if content_type else None,
            series_title=str(series_title) if series_title else None,
            season=season,
            episode=episode,
            episode_label=episode_label,
            artist=str(artist) if artist else None,
            album=str(album) if album else None,
            app_name=str(app_name) if app_name else None,
            player_entity_id=state.entity_id,
            player_name=str(friendly_name),
            player_state=state.state,
            duration=duration_val,
            position=position_val,
            position_updated_at=_serialize_timestamp(
                attrs.get("media_position_updated_at")
            ),
            badges=badges[:7],
            active_players=active_summaries,
            pinned_player=self._pinned_player,
            fallback_index=self._fallback_index,
            fallback_count=len(self.fallback_posters),
            fallback_accent="gold",
            is_grace_period=False,
            entry_id=self.entry.entry_id,
            configured_players=list(self.media_players),
        )

    def _build_idle_snapshot(self) -> CinemaPosterData:
        """Build the standby Coming Soon snapshot."""
        count = len(self.fallback_posters)
        idx = self._fallback_index % count if count else 0
        slide = (
            self.fallback_posters[idx]
            if count
            else BUILTIN_FALLBACK_POSTERS[0]
        )

        image_url = slide.get("image_url") or None

        return CinemaPosterData(
            mode=MODE_IDLE,
            marquee_text=self.marquee_idle,
            title=slide.get("title", "COMING SOON"),
            subtitle=slide.get("subtitle", ""),
            tagline=slide.get("tagline", ""),
            poster_url=image_url,
            badges=["COMING SOON"] if image_url else [],
            active_players=[],
            pinned_player=None,
            fallback_index=idx,
            fallback_count=count,
            fallback_accent=slide.get("accent", "gold"),
            is_grace_period=False,
            entry_id=self.entry.entry_id,
            configured_players=list(self.media_players),
        )
