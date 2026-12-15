"""TMDB (The Movie Database) client with smart title cleaning and caching."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import logging
import re
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import (
    DEFAULT_TMDB_LANGUAGE,
    TMDB_API_BASE,
    TMDB_BACKDROP_SIZE,
    TMDB_IMAGE_BASE,
    TMDB_POSTER_SIZE,
)

_LOGGER = logging.getLogger(__name__)

_REQUEST_TIMEOUT = ClientTimeout(total=10)
_CACHE_TTL_HIT = timedelta(hours=24)
_CACHE_TTL_MISS = timedelta(minutes=15)
_UPCOMING_TTL = timedelta(hours=6)

_YEAR_PAREN_RE = re.compile(r"\s*[\(\[]\s*((?:19|20)\d{2})\s*[\)\]]\s*")
_FILE_EXT_RE = re.compile(r"\.(mkv|mp4|avi|m4v|mov|ts|wmv|webm)$", re.IGNORECASE)
_EPISODE_TAG_RE = re.compile(r"\bS\d{1,2}\s*[\.\-_ ]?E\d{1,2}\b.*$", re.IGNORECASE)
_QUALITY_NOISE_RE = re.compile(
    r"\b(2160p|1080p|720p|480p|4k|uhd|hdr10\+?|hdr|dv|dovi|dolby[\s._-]*vision|"
    r"atmos|truehd|dts[\s._-]*hd|dts[\s._-]*x|bluray|blu[\s._-]*ray|remux|"
    r"web[\s._-]*dl|webrip|hdtv|x264|x265|hevc|h\.?264|h\.?265|av1|aac|ac3|"
    r"extended|unrated|director'?s[\s._-]*cut|imax|proper|repack)\b.*$",
    re.IGNORECASE,
)
_BRACKET_NOISE_RE = re.compile(r"\[[^\]]*\]")


def clean_media_title(raw_title: str) -> tuple[str, int | None]:
    """Normalize a media_player title and extract an optional release year.

    Examples:
      "Dune: Part Two (2024)" -> ("Dune: Part Two", 2024)
      "Blade.Runner.2049.2017.2160p.UHD.BluRay.mkv" -> ("Blade Runner 2049", 2017)
      "Interstellar [4K HDR]" -> ("Interstellar", None)
    """
    text = str(raw_title or "").strip()
    if not text:
        return "", None

    year: int | None = None

    # Remove file extensions first
    text = _FILE_EXT_RE.sub("", text)

    # Extract explicit parenthesized/bracketed year e.g. "(2024)"
    year_match = _YEAR_PAREN_RE.search(text)
    if year_match:
        year = int(year_match.group(1))
        text = _YEAR_PAREN_RE.sub(" ", text)

    # Drop bracketed tags like [4K], [HDR]
    text = _BRACKET_NOISE_RE.sub(" ", text)

    # Replace dots/underscores when title looks like a scene filename (no spaces, multiple dots)
    if " " not in text and text.count(".") >= 2:
        text = text.replace(".", " ")
    text = text.replace("_", " ")

    # Trim episode/quality suffixes
    text = _EPISODE_TAG_RE.sub("", text)
    text = _QUALITY_NOISE_RE.sub("", text)

    # If a trailing 4-digit year remains after stripping quality tags (e.g. "Inception 2010")
    if year is None:
        trailing_year = re.search(r"\s+((?:19|20)\d{2})\s*$", text)
        if trailing_year:
            candidate_title = text[: trailing_year.start()].strip(" -–—:.")
            # Guard against titles that ARE years or end in a franchise number like "Blade Runner 2049"
            if candidate_title and int(trailing_year.group(1)) <= datetime.now().year + 2:
                year = int(trailing_year.group(1))
                text = candidate_title

    cleaned = re.sub(r"\s+", " ", text).strip(" -–—:.")
    return cleaned, year


def build_image_url(path: str | None, size: str = TMDB_POSTER_SIZE) -> str | None:
    """Build a full TMDB CDN image URL from a relative path."""
    if not path:
        return None
    clean_path = str(path).strip()
    if not clean_path:
        return None
    if clean_path.startswith("http://") or clean_path.startswith("https://"):
        return clean_path
    if not clean_path.startswith("/"):
        clean_path = f"/{clean_path}"
    return f"{TMDB_IMAGE_BASE}/{size}{clean_path}"


def format_runtime(minutes: Any) -> str | None:
    """Format runtime in minutes into concise theater notation (e.g. '2h 46m')."""
    try:
        total = int(minutes)
    except (TypeError, ValueError):
        return None
    if total <= 0:
        return None
    hours, mins = divmod(total, 60)
    if hours and mins:
        return f"{hours}h {mins}m"
    if hours:
        return f"{hours}h"
    return f"{mins}m"


@dataclass
class TMDBMetadata:
    """Normalized theatrical poster and metadata returned by TMDB."""

    tmdb_id: int
    media_type: str  # "movie" | "tv"
    title: str
    poster_url: str | None
    backdrop_url: str | None = None
    tagline: str = ""
    release_year: str | None = None
    rating: float | None = None
    runtime: str | None = None
    genres: list[str] | None = None
    overview: str = ""

    def as_dict(self) -> dict[str, Any]:
        """Serialize to JSON-safe dict for sensor attributes and WebSocket replies."""
        return {
            "tmdb_id": self.tmdb_id,
            "media_type": self.media_type,
            "title": self.title,
            "poster_url": self.poster_url,
            "backdrop_url": self.backdrop_url,
            "tagline": self.tagline,
            "release_year": self.release_year,
            "rating": self.rating,
            "runtime": self.runtime,
            "genres": self.genres or [],
            "overview": self.overview,
        }


def _score_candidate(
    item: dict[str, Any],
    query_lower: str,
    year: int | None,
    expected_type: str | None,
) -> float:
    """Score a TMDB search result to select the most accurate theatrical match."""
    score = 0.0
    if not item.get("poster_path"):
        score -= 40.0

    item_type = item.get("media_type") or expected_type or "movie"
    if expected_type and item_type == expected_type:
        score += 15.0

    names = [
        str(item.get("title") or "").strip().lower(),
        str(item.get("original_title") or "").strip().lower(),
        str(item.get("name") or "").strip().lower(),
        str(item.get("original_name") or "").strip().lower(),
    ]
    if query_lower in names:
        score += 50.0
    elif any(n.startswith(query_lower) or query_lower in n for n in names if n):
        score += 20.0

    date_str = str(item.get("release_date") or item.get("first_air_date") or "")
    if year and len(date_str) >= 4 and date_str[:4].isdigit():
        diff = abs(int(date_str[:4]) - year)
        if diff == 0:
            score += 40.0
        elif diff == 1:
            score += 18.0
        else:
            score -= min(25.0, diff * 2.0)

    popularity = float(item.get("popularity") or 0.0)
    vote_count = float(item.get("vote_count") or 0.0)
    score += min(25.0, popularity * 0.25)
    score += min(15.0, vote_count * 0.005)
    return score


class TMDBClient:
    """Async TMDB v3/v4 API client with TTL caching."""

    def __init__(
        self,
        session: ClientSession,
        api_key: str,
        language: str = DEFAULT_TMDB_LANGUAGE,
    ) -> None:
        """Initialize the TMDB client.

        Accepts either a TMDB v3 API Key (32-char hex string) or a TMDB v4
        Read Access Token (JWT starting with 'eyJ...').
        """
        self._session = session
        self._api_key = api_key.strip()
        self._language = (language or DEFAULT_TMDB_LANGUAGE).strip()
        self._lookup_cache: dict[str, tuple[datetime, TMDBMetadata | None]] = {}
        self._upcoming_cache: tuple[datetime, list[dict[str, str]]] | None = None

    @property
    def configured(self) -> bool:
        """Return True if an API key/token is configured."""
        return bool(self._api_key)

    @property
    def _is_bearer_token(self) -> bool:
        """Detect TMDB v4 Read Access Token vs v3 API key."""
        return len(self._api_key) > 45 or "." in self._api_key

    async def _async_get(
        self, path: str, params: dict[str, Any] | None = None
    ) -> dict[str, Any] | None:
        """Perform an authenticated GET request to TMDB."""
        if not self._api_key:
            return None

        url = f"{TMDB_API_BASE}{path}"
        query: dict[str, Any] = {"language": self._language}
        if params:
            query.update(params)

        headers: dict[str, str] = {"Accept": "application/json"}
        if self._is_bearer_token:
            headers["Authorization"] = f"Bearer {self._api_key}"
        else:
            query["api_key"] = self._api_key

        try:
            async with self._session.get(
                url, params=query, headers=headers, timeout=_REQUEST_TIMEOUT
            ) as resp:
                if resp.status == 401:
                    _LOGGER.warning("TMDB API authentication failed (HTTP 401)")
                    return {"_auth_error": True}
                if resp.status != 200:
                    _LOGGER.debug("TMDB %s returned HTTP %s", path, resp.status)
                    return None
                return await resp.json()
        except (ClientError, TimeoutError) as err:
            _LOGGER.debug("TMDB request error for %s: %s", path, err)
            return None

    async def async_validate_key(self) -> bool:
        """Validate the configured TMDB API key/token."""
        if not self._api_key:
            return True
        data = await self._async_get("/configuration")
        if data is None:
            return False
        return not data.get("_auth_error", False)

    async def async_lookup_media(
        self,
        title: str | None,
        *,
        series_title: str | None = None,
        content_type: str | None = None,
        year: int | None = None,
    ) -> TMDBMetadata | None:
        """Look up theatrical poster and metadata for a movie or TV series."""
        if not self._api_key:
            return None

        raw_query = series_title if series_title else title
        if not raw_query:
            return None

        cleaned, parsed_year = clean_media_title(str(raw_query))
        if not cleaned:
            return None

        search_year = year or parsed_year
        ct = (content_type or "").lower()
        if series_title or ct in {"tvshow", "episode", "season"}:
            media_kind = "tv"
        elif ct in {"movie", "video"}:
            media_kind = "movie"
        elif ct in {"music", "track", "playlist"}:
            return None
        else:
            media_kind = "multi"

        cache_key = f"{media_kind}:{cleaned.lower()}:{search_year or ''}"
        now = datetime.utcnow()
        cached = self._lookup_cache.get(cache_key)
        if cached and cached[0] > now:
            return cached[1]

        result = await self._async_search_and_hydrate(cleaned, media_kind, search_year)
        ttl = _CACHE_TTL_HIT if result is not None else _CACHE_TTL_MISS
        self._lookup_cache[cache_key] = (now + ttl, result)
        return result

    async def _async_search_and_hydrate(
        self, query: str, media_kind: str, year: int | None
    ) -> TMDBMetadata | None:
        """Search TMDB and fetch full details (tagline, runtime, genres)."""
        params: dict[str, Any] = {"query": query, "include_adult": "false"}
        if media_kind == "movie" and year:
            params["year"] = year
        elif media_kind == "tv" and year:
            params["first_air_date_year"] = year

        endpoint = f"/search/{media_kind}"
        data = await self._async_get(endpoint, params)
        results = (data or {}).get("results") or []

        # Retry without year if strict year filtering returned nothing
        if not results and year:
            params.pop("year", None)
            params.pop("first_air_date_year", None)
            data = await self._async_get(endpoint, params)
            results = (data or {}).get("results") or []

        # Fallback from specific movie/tv search to multi search if needed
        if not results and media_kind != "multi":
            data = await self._async_get(
                "/search/multi", {"query": query, "include_adult": "false"}
            )
            results = [
                r
                for r in ((data or {}).get("results") or [])
                if r.get("media_type") in {"movie", "tv"}
            ]

        if not results:
            return None

        expected_type = None if media_kind == "multi" else media_kind
        query_lower = query.lower()
        candidates = [
            r
            for r in results
            if r.get("media_type", expected_type or "movie") in {"movie", "tv"}
        ]
        if not candidates:
            return None

        best = max(
            candidates,
            key=lambda item: _score_candidate(item, query_lower, year, expected_type),
        )
        best_type = best.get("media_type") or expected_type or "movie"
        tmdb_id = best.get("id")
        if not tmdb_id:
            return None

        # Fetch detail record for tagline, runtime, and genres
        details = await self._async_get(f"/{best_type}/{tmdb_id}")
        record = details if details and not details.get("_auth_error") else best

        poster_path = record.get("poster_path") or best.get("poster_path")
        backdrop_path = record.get("backdrop_path") or best.get("backdrop_path")
        date_str = str(
            record.get("release_date")
            or record.get("first_air_date")
            or best.get("release_date")
            or best.get("first_air_date")
            or ""
        )
        release_year = date_str[:4] if len(date_str) >= 4 else None

        vote_avg = record.get("vote_average")
        rating: float | None = None
        if vote_avg is not None:
            try:
                val = round(float(vote_avg), 1)
                if val > 0:
                    rating = val
            except (TypeError, ValueError):
                rating = None

        runtime_minutes = record.get("runtime")
        if runtime_minutes is None:
            ep_runtimes = record.get("episode_run_time")
            if isinstance(ep_runtimes, list) and ep_runtimes:
                runtime_minutes = ep_runtimes[0]

        genres = [
            str(g.get("name"))
            for g in (record.get("genres") or [])
            if isinstance(g, dict) and g.get("name")
        ][:3]

        return TMDBMetadata(
            tmdb_id=int(tmdb_id),
            media_type=str(best_type),
            title=str(
                record.get("title")
                or record.get("name")
                or best.get("title")
                or best.get("name")
                or query
            ),
            poster_url=build_image_url(poster_path, TMDB_POSTER_SIZE),
            backdrop_url=build_image_url(backdrop_path, TMDB_BACKDROP_SIZE),
            tagline=str(record.get("tagline") or "").strip(),
            release_year=release_year,
            rating=rating,
            runtime=format_runtime(runtime_minutes),
            genres=genres,
            overview=str(record.get("overview") or "").strip(),
        )

    async def async_get_upcoming_posters(self, limit: int = 10) -> list[dict[str, str]]:
        """Fetch upcoming theatrical movie posters for Coming Soon standby rotation."""
        if not self._api_key:
            return []

        now = datetime.utcnow()
        if self._upcoming_cache and self._upcoming_cache[0] > now:
            return self._upcoming_cache[1][:limit]

        data = await self._async_get("/movie/upcoming", {"page": 1})
        results = (data or {}).get("results") or []

        slides: list[dict[str, str]] = []
        for item in results:
            poster_url = build_image_url(item.get("poster_path"), TMDB_POSTER_SIZE)
            if not poster_url:
                continue
            title = str(item.get("title") or "").strip()
            if not title:
                continue
            release_date = str(item.get("release_date") or "").strip()
            subtitle = f"In Theaters · {release_date}" if release_date else "Coming Soon to Theaters"
            vote_avg = item.get("vote_average")
            tagline = ""
            if vote_avg:
                try:
                    score = round(float(vote_avg), 1)
                    if score > 0:
                        tagline = f"TMDB ★ {score}"
                except (TypeError, ValueError):
                    pass
            slides.append(
                {
                    "title": title,
                    "subtitle": subtitle,
                    "image_url": poster_url,
                    "tagline": tagline,
                    "accent": "gold",
                }
            )
            if len(slides) >= max(limit, 12):
                break

        if slides:
            self._upcoming_cache = (now + _UPCOMING_TTL, slides)
        return slides[:limit]
