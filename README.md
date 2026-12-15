# Cinema Poster for Home Assistant

Turn any Home Assistant dashboard, wall-mounted tablet, or theater display into a **Classic Cinema Lightbox** movie poster that automatically updates based on what your media players are currently playing — with **zero external API keys required**.

## Features

- **Native Home Assistant Custom Integration + Bundled Lovelace Card** — Set up via the UI (**Settings → Devices & Services → Add Integration → Cinema Poster**). The Lovelace card (`cinema-poster-card.js`) is automatically served and registered with Home Assistant.
- **Works Out of the Box (`entity_picture`)** — Uses artwork directly from Plex, Jellyfin, Kodi, Emby, Apple TV, Chromecast, Roku, and any other `media_player` entity.
- **Smart Portrait & Landscape Framing** — Portrait movie posters (Plex, Jellyfin, Kodi) fill the lightbox edge-to-edge; landscape/square artwork (Apple TV, Chromecast, YouTube) automatically renders over a blurred ambient cinema backdrop so titles and faces are never awkwardly cropped.
- **Multi-Media-Player Priority & Room Switcher** — Watches multiple `media_player` entities in priority order. When 2 or more rooms are active at once, subtle switcher pills appear right on the poster so you can tap between rooms.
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
3. Configure:
   - **Display Name** (e.g., `Cinema Poster` or `Home Theater Poster`)
   - **Media Players (priority order)** — select all `media_player` entities you want to track
   - **Marquee Headers** — customize `NOW SHOWING`, `INTERMISSION`, and `COMING SOON`
   - **Grace period before standby** — keeps the poster visible briefly (default `15s`) during episode transitions
   - **Coming Soon / Fallback Posters** — optional list of local `/local/posters/...` images or URLs (one per line):
     ```text
     /local/posters/dune.jpg
     Interstellar | 10th Anniversary Screening | /local/posters/interstellar.jpg | COMING FRIDAY
     Blade Runner 2049 | 4K Laser Projection | /local/posters/br2049.jpg
     ```
     *(Leave blank to use the built-in Art Deco cinema marquee slides!)*

This creates a sensor entity such as `sensor.cinema_poster_now_playing` and automatically registers the `custom:cinema-poster-card` Lovelace card.

### 2. Create a Fullscreen Movie Poster Dashboard
1. Create a new Dashboard (or View) and set the View Type to **Panel (1 card)**.
2. Click **Add Card** and choose **Cinema Poster** (or paste the YAML below):

```yaml
type: custom:cinema-poster-card
entity: sensor.cinema_poster_now_playing
theme: classic          # classic | crimson | noir | minimal
panel_mode: true
poster_fit: auto        # auto | cover | contain
show_marquee: true
show_progress: true
show_badges: true
show_clock: standby     # standby | always | never
clock_24h: false
show_player_switcher: true
tap_action: more-info   # more-info | controls | none
glow_intensity: medium  # none | subtle | medium | strong
```

> **Tip:** You can also use the card directly without configuring the sensor by passing `media_players: [media_player.living_room, media_player.theater]`, though connecting it to the integration sensor unlocks Coming Soon rotation, grace periods, server-side metadata normalization, and service calls.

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
