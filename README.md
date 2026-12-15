# Cinema Poster for Home Assistant

Turn any Home Assistant dashboard, wall-mounted tablet, or theater display into a **Classic Cinema Lightbox** movie poster that automatically updates based on what your media players are currently playing — with **built-in `entity_picture` support** plus **optional TMDB theatrical posters, taglines, ratings, and live "Coming Soon" upcoming releases**.

## Features

- **Native Home Assistant Custom Integration + Bundled Lovelace Card** — Set up via the UI (**Settings → Devices & Services → Add Integration → Cinema Poster**). The Lovelace card (`cinema-poster-card.js`) is automatically served and registered with Home Assistant.
- **Works Out of the Box (`entity_picture`) + Optional TMDB Theatrical Posters** — Uses media player artwork out of the box with zero API keys, OR add a free **TMDB API Key / Read Access Token** once in the integration to automatically fetch crisp vertical theatrical movie/TV posters, taglines, release year, runtime, and star ratings across **every** single-player card and multi-player sensor (cached server-side; your API key is never exposed to the browser).
- **Custom "Coming Soon" Movie List or Live TMDB Upcoming** — When nothing is playing, simply type movie or TV show names (e.g. `Dune: Part Two`, `Interstellar (2014) | Friday Night Feature`) to pull their theatrical posters automatically from TMDB, mix in local `/local/posters/...` images, or leave blank to rotate live **TMDB Upcoming** releases or built-in Art Deco cinema slides.
- **Smart Portrait & Landscape Framing** — Portrait movie posters (Plex, Jellyfin, Kodi) fill the lightbox edge-to-edge; landscape/square artwork (Apple TV, Chromecast, YouTube) automatically renders over a blurred ambient cinema backdrop so titles and faces are never awkwardly cropped.
- **Per-Room Single Media Player OR Multi-Player Priority** — Pick a single `media_player.*` entity directly inside each card so you can run multiple independent Cinema Poster displays across different rooms in your home — OR point a card at a Cinema Poster integration sensor to combine multiple media players in priority order with one-tap room switcher pills.
- **Classic Cinema Lightbox Styling** — Illuminated marquee header (`NOW SHOWING` / `INTERMISSION` / `COMING SOON`), backlit theater bezel, smooth crossfades, cinema format badges (`FEATURE FILM`, `EPISODE`, `PLEX`, `4K UHD`, `DOLBY ATMOS`, etc.), and a smoothly interpolated live progress bar.
- **Rotating "Coming Soon" Standby Mode** — When nothing is playing (after an optional grace period), rotates through your custom `/local/posters/...` images or built-in Art Deco cinema marquee slides alongside a crisp cinema clock.
- **4 Built-in Themes** — `classic` (Gold Lightbox), `crimson` (Vintage Velvet Theater), `noir` (Monochrome Obsidian), and `minimal` (Frameless).

---

## Try the Interactive Local Preview

You can preview and interact with the actual Lovelace card right now in any browser (no Home Assistant instance or build step required):

1. From the project root, start a quick local web server (browsers like Safari block loading `../custom_components/...` directly over `file://`):
   ```bash
   python3 -m http.server 8765
   ```
2. Open `http://127.0.0.1:8765/preview/index.html` in your browser.
3. Toggle **Play / Pause / Idle** across simulated media players, test portrait vs. landscape artwork framing, switch themes, and cycle **Coming Soon** standby posters.

---

## Installation in Home Assistant

### Option 1: Manual Installation
1. Copy `custom_components/cinema_poster` into your Home Assistant config directory:
   ```text
   /config/custom_components/cinema_poster/
   ```
2. Restart Home Assistant.

### Option 2: HACS (Custom Repository)
1. Push this repository to GitHub.
2. In Home Assistant, open **HACS → Integrations → ⋮ → Custom repositories**.
3. Add your repository URL with category **Integration**, install **Cinema Poster**, and restart Home Assistant.

---

## Setup

### 1. Add the Integration
1. Go to **Settings → Devices & Services → Add Integration**.
2. Search for **Cinema Poster**.
3. Configure any optional settings and click **Submit**:
   - **TMDB API Key or Read Access Token (optional):** Get a free key at https://www.themoviedb.org/settings/api (supports both v3 API Keys and v4 Read Access Tokens). Once entered here, **every** single-player card and multi-player sensor automatically gets cached vertical theatrical posters, movie taglines, release year, runtime, ratings, and optional live **TMDB Upcoming** standby posters!
   - **Media Players (optional):** Leave empty if you plan to pick a single `media_player` directly inside each dashboard card, or select multiple players to drive a combined `sensor.cinema_poster_now_playing` priority sensor.

### 2. Create a Fullscreen Movie Poster Dashboard
1. Create a new Dashboard (or View) and set the View Type to **Panel (1 card)**.
2. Click **Add Card** and choose **Cinema Poster**.
3. In the visual card editor, choose **Single Media Player** and pick the room's `media_player` entity (so you can have separate Cinema Poster displays in your Theater, Living Room, Bedroom, etc.) — or switch to **Multi-Player Sensor** to bind to `sensor.cinema_poster_now_playing`.

#### Example A: Dedicated Single-Room Display (`media_player.*`)
```yaml
type: custom:cinema-poster-card
entity: media_player.home_theater_plex
theme: classic          # classic | crimson | noir | minimal
panel_mode: true
poster_fit: auto        # auto | cover | contain
show_marquee: true
show_progress: true
show_badges: true
show_tagline: true
show_clock: standby     # standby | always | never
clock_24h: false
include_paused: true
tmdb_mode: auto         # auto | prefer | fallback | never
tap_action: more-info   # more-info | controls | none
glow_intensity: medium  # none | subtle | medium | strong
fallback_interval: 30
fallback_posters: |
  Dune: Part Two
  Interstellar (2014) | Friday Night Feature
  Blade Runner 2049
  /local/posters/custom_poster.jpg
```

#### Example B: Multi-Player Priority Display (`sensor.*`)
```yaml
type: custom:cinema-poster-card
entity: sensor.cinema_poster_now_playing
theme: classic
panel_mode: true
show_player_switcher: true
```

---

## Services

| Service | Description |
| --- | --- |
| `cinema_poster.select_player` | Pin a specific `media_player` entity until it stops playing or the override is cleared. |
| `cinema_poster.clear_override` | Return to automatic media player priority order. |
| `cinema_poster.next_fallback` | Immediately advance to the next "Coming Soon" standby poster. |
| `cinema_poster.refresh` | Force an immediate re-evaluation of all watched media players. |

---

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```
