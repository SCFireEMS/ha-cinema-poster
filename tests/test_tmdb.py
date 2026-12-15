"""Unit tests for TMDB client title cleaning, scoring, lookup, and caching."""

from __future__ import annotations

import asyncio
import unittest
from typing import Any

# Ensure HA & aiohttp stubs are loaded before importing custom_components
from tests.test_coordinator import _install_ha_stubs_if_needed

_install_ha_stubs_if_needed()

from custom_components.cinema_poster.const import (  # noqa: E402
    CONF_FALLBACK_POSTERS,
    CONF_IDLE_TIMEOUT,
    CONF_MEDIA_PLAYERS,
    MODE_IDLE,
)
from custom_components.cinema_poster.coordinator import (  # noqa: E402
    CinemaPosterCoordinator,
)
from custom_components.cinema_poster.tmdb import (  # noqa: E402
    TMDBClient,
    build_image_url,
    clean_media_title,
    format_runtime,
)
from homeassistant.config_entries import ConfigEntry  # noqa: E402
from homeassistant.core import HomeAssistant  # noqa: E402


class _FakeResponse:
    def __init__(self, status: int, payload: dict[str, Any]) -> None:
        self.status = status
        self._payload = payload

    async def __aenter__(self) -> _FakeResponse:
        return self

    async def __aexit__(self, *_args: Any) -> None:
        return None

    async def json(self) -> dict[str, Any]:
        return self._payload


class _FakeSession:
    def __init__(self, routes: dict[str, dict[str, Any]]) -> None:
        self._routes = routes
        self.calls: list[tuple[str, dict[str, Any], dict[str, Any]]] = []

    def get(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, Any] | None = None,
        timeout: Any = None,
    ) -> _FakeResponse:
        self.calls.append((url, dict(params or {}), dict(headers or {})))
        for suffix, payload in self._routes.items():
            if url.endswith(suffix):
                return _FakeResponse(200, payload)
        return _FakeResponse(404, {})


class TestTMDBHelpers(unittest.TestCase):
    """Verify media title cleaning and formatting helpers."""

    def test_clean_media_title_extracts_year_and_strips_noise(self) -> None:
        self.assertEqual(clean_media_title("Dune: Part Two (2024)"), ("Dune: Part Two", 2024))
        self.assertEqual(
            clean_media_title("Interstellar.2014.2160p.UHD.BluRay.HDR.mkv"),
            ("Interstellar", 2014),
        )
        self.assertEqual(clean_media_title("Arrival [4K HDR]"), ("Arrival", None))

    def test_format_runtime_and_image_url(self) -> None:
        self.assertEqual(format_runtime(166), "2h 46m")
        self.assertEqual(format_runtime(120), "2h")
        self.assertEqual(format_runtime(45), "45m")
        self.assertIsNone(format_runtime(0))
        self.assertEqual(
            build_image_url("/abc123.jpg"),
            "https://image.tmdb.org/t/p/w780/abc123.jpg",
        )


class TestTMDBClient(unittest.TestCase):
    """Verify async TMDB lookup, bearer/v3 auth, caching, and upcoming posters."""

    def test_v3_lookup_hydrates_and_caches(self) -> None:
        session = _FakeSession(
            {
                "/search/movie": {
                    "results": [
                        {
                            "id": 693134,
                            "title": "Dune: Part Two",
                            "release_date": "2024-02-27",
                            "poster_path": "/dune2.jpg",
                            "backdrop_path": "/dune2_bg.jpg",
                            "popularity": 180.0,
                            "vote_count": 5000,
                        }
                    ]
                },
                "/movie/693134": {
                    "id": 693134,
                    "title": "Dune: Part Two",
                    "tagline": "Long live the fighters.",
                    "release_date": "2024-02-27",
                    "runtime": 166,
                    "vote_average": 8.34,
                    "poster_path": "/dune2.jpg",
                    "backdrop_path": "/dune2_bg.jpg",
                    "genres": [{"name": "Science Fiction"}, {"name": "Adventure"}],
                },
            }
        )
        client = TMDBClient(session, "1234567890abcdef1234567890abcdef")  # type: ignore[arg-type]

        meta1 = asyncio.run(
            client.async_lookup_media("Dune: Part Two (2024)", content_type="movie")
        )
        self.assertIsNotNone(meta1)
        assert meta1 is not None
        self.assertEqual(meta1.poster_url, "https://image.tmdb.org/t/p/w780/dune2.jpg")
        self.assertEqual(meta1.tagline, "Long live the fighters.")
        self.assertEqual(meta1.release_year, "2024")
        self.assertEqual(meta1.runtime, "2h 46m")
        self.assertEqual(meta1.rating, 8.3)
        self.assertEqual(len(session.calls), 2)
        # v3 key uses query param rather than Authorization header
        self.assertIn("api_key", session.calls[0][1])

        # Second call hits TTL cache (zero additional HTTP requests)
        meta2 = asyncio.run(
            client.async_lookup_media("Dune: Part Two (2024)", content_type="movie")
        )
        self.assertEqual(meta2, meta1)
        self.assertEqual(len(session.calls), 2)

    def test_v4_bearer_token_and_upcoming_posters(self) -> None:
        session = _FakeSession(
            {
                "/movie/upcoming": {
                    "results": [
                        {
                            "title": "Project Hail Mary",
                            "release_date": "2026-03-20",
                            "poster_path": "/hailmary.jpg",
                            "vote_average": 8.6,
                        }
                    ]
                }
            }
        )
        token = "eyJhbGciOiJIUzI1NiJ9.fake_payload.fake_signature_1234567890"
        client = TMDBClient(session, token)  # type: ignore[arg-type]

        slides = asyncio.run(client.async_get_upcoming_posters(limit=5))
        self.assertEqual(len(slides), 1)
        self.assertEqual(slides[0]["title"], "Project Hail Mary")
        self.assertEqual(
            slides[0]["image_url"], "https://image.tmdb.org/t/p/w780/hailmary.jpg"
        )
        self.assertIn("Authorization", session.calls[0][2])
        self.assertTrue(session.calls[0][2]["Authorization"].startswith("Bearer "))

    def test_coordinator_resolves_coming_soon_movie_names(self) -> None:
        session = _FakeSession(
            {
                "/search/multi": {
                    "results": [
                        {
                            "id": 693134,
                            "media_type": "movie",
                            "title": "Dune: Part Two",
                            "release_date": "2024-02-27",
                            "poster_path": "/dune2.jpg",
                            "popularity": 180.0,
                            "vote_count": 5000,
                        }
                    ]
                },
                "/movie/693134": {
                    "id": 693134,
                    "title": "Dune: Part Two",
                    "tagline": "Long live the fighters.",
                    "release_date": "2024-02-27",
                    "runtime": 166,
                    "vote_average": 8.3,
                    "poster_path": "/dune2.jpg",
                },
            }
        )
        client = TMDBClient(session, "1234567890abcdef1234567890abcdef")  # type: ignore[arg-type]
        hass = HomeAssistant()
        entry = ConfigEntry(
            entry_id="entry_tmdb",
            data={
                CONF_MEDIA_PLAYERS: ["media_player.theater"],
                CONF_IDLE_TIMEOUT: 0,
                CONF_FALLBACK_POSTERS: "Dune: Part Two | Friday Night IMAX",
            },
        )
        coord = CinemaPosterCoordinator(hass, entry, tmdb_client=client)
        coord.async_recompute()
        self.assertEqual(coord.data.mode, MODE_IDLE)
        self.assertIsNone(coord.data.poster_url)

        asyncio.run(coord._async_resolve_fallback_posters())
        self.assertEqual(coord.data.title, "Dune: Part Two")
        self.assertEqual(coord.data.subtitle, "Friday Night IMAX")
        self.assertEqual(coord.data.tagline, "Long live the fighters.")
        self.assertEqual(
            coord.data.poster_url, "https://image.tmdb.org/t/p/w780/dune2.jpg"
        )


if __name__ == "__main__":
    unittest.main()
