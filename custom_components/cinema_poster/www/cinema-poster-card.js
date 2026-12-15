/**
 * Cinema Poster Card — Classic Cinema Lightbox for Home Assistant
 *
 * Designed for Home Assistant Panel-view dashboards (wall tablets, TVs, kiosks)
 * as well as standard Lovelace cards. Works seamlessly with the Cinema Poster
 * custom integration sensor or directly with media_player entities.
 */

const CARD_VERSION = "1.3.0";

const DEFAULT_CONFIG = {
  entity: "",
  media_players: [],
  theme: "classic", // classic | crimson | noir | minimal
  panel_mode: true,
  poster_fit: "auto", // auto | cover | contain
  aspect_ratio: "2 / 3",
  show_marquee: true,
  show_progress: true,
  show_badges: true,
  show_tagline: true,
  show_clock: "standby", // standby | always | never
  clock_24h: false,
  show_player_switcher: true,
  show_controls: false,
  tap_action: "more-info", // more-info | controls | none
  glow_intensity: "medium", // none | subtle | medium | strong
  include_paused: true,
  tmdb_mode: "auto", // auto | prefer | fallback | never
  marquee_playing: "",
  marquee_paused: "",
  marquee_idle: "",
  fallback_posters: "",
  fallback_interval: 30,
};

const BUILTIN_FALLBACK_POSTERS = [
  {
    title: "FEATURE PRESENTATION",
    subtitle: "Waiting for the next showing",
    image_url: "",
    tagline: "START PLAYBACK ON THIS MEDIA PLAYER",
    accent: "gold",
  },
  {
    title: "COMING SOON",
    subtitle: "Matinee & Evening Showings",
    image_url: "",
    tagline: "HOME THEATER LIGHTBOX",
    accent: "crimson",
  },
  {
    title: "NOW IN THEATERS",
    subtitle: "Lights down · Sound up",
    image_url: "",
    tagline: "ADD CUSTOM POSTERS IN CARD SETTINGS",
    accent: "amber",
  },
];

const CONTENT_TYPE_LABELS = {
  movie: "FEATURE FILM",
  video: "FEATURE FILM",
  tvshow: "SERIES",
  episode: "EPISODE",
  season: "SERIES",
  music: "SOUNDTRACK",
  track: "SOUNDTRACK",
  channel: "LIVE TV",
  playlist: "PLAYLIST",
};

const BADGE_PATTERNS = [
  [/\b(4k|2160p|uhd)\b/i, "4K UHD"],
  [/\b(1080p|fhd)\b/i, "1080P"],
  [/\b(dolby[\s._-]*vision|dovi|dv)\b/i, "DOLBY VISION"],
  [/\b(hdr10\+|hdr10|hdr)\b/i, "HDR"],
  [/\b(atmos|truehd)\b/i, "DOLBY ATMOS"],
  [/\b(dts[\s._-]*x|dts[\s._-]*hd)\b/i, "DTS:X"],
  [/\b(5\.1|7\.1)\b/i, "SURROUND"],
];

function looksLikeUrl(value) {
  const lowered = String(value || "").toLowerCase();
  return (
    lowered.startsWith("http://") ||
    lowered.startsWith("https://") ||
    lowered.startsWith("/local/") ||
    lowered.startsWith("/api/") ||
    lowered.startsWith("/cinema_poster/") ||
    lowered.startsWith("data:image/")
  );
}

function titleFromUrl(url) {
  if (!url) return "Coming Soon";
  const cleaned = String(url).split("?")[0].replace(/\/+$/, "");
  const filename = cleaned.split("/").pop() || "";
  const stem = filename.includes(".") ? filename.slice(0, filename.lastIndexOf(".")) : filename;
  const words = stem.replace(/[_\-]+/g, " ").trim();
  if (!words) return "Coming Soon";
  return words.replace(/\b\w/g, (ch) => ch.toUpperCase());
}

function cleanDisplayMovieTitle(raw) {
  const text = String(raw || "").trim();
  const yearMatch = text.match(/\s*[\(\[]\s*((?:19|20)\d{2})\s*[\)\]]\s*$/);
  if (yearMatch) {
    return {
      title: text.slice(0, yearMatch.index).trim() || text,
      year: yearMatch[1],
    };
  }
  return { title: text, year: null };
}

function parsePosterLine(line) {
  const parts = line.split("|").map((p) => p.trim());
  if (parts.length === 1) {
    if (!parts[0]) return null;
    if (looksLikeUrl(parts[0])) {
      return {
        title: titleFromUrl(parts[0]),
        subtitle: "Coming Soon",
        image_url: parts[0],
        tagline: "",
        accent: "gold",
        tmdb_query: "",
      };
    }
    const { title, year } = cleanDisplayMovieTitle(parts[0]);
    return {
      title,
      subtitle: year ? `Coming Soon · ${year}` : "Coming Soon",
      image_url: "",
      tagline: "",
      accent: "gold",
      tmdb_query: parts[0],
    };
  }
  if (parts.length === 2) {
    if (looksLikeUrl(parts[1])) {
      return {
        title: parts[0] || titleFromUrl(parts[1]),
        subtitle: "",
        image_url: parts[1],
        tagline: "",
        accent: "gold",
        tmdb_query: "",
      };
    }
    const { title } = cleanDisplayMovieTitle(parts[0]);
    return {
      title,
      subtitle: parts[1],
      image_url: "",
      tagline: "",
      accent: "gold",
      tmdb_query: parts[0],
    };
  }
  const [title, subtitle, imageUrl, tagline = ""] = parts;
  if (!title && !imageUrl) return null;
  const cleaned = title && !imageUrl ? cleanDisplayMovieTitle(title).title : title;
  return {
    title: cleaned || titleFromUrl(imageUrl),
    subtitle: subtitle || "",
    image_url: imageUrl || "",
    tagline: tagline || "",
    accent: "gold",
    tmdb_query: title && !imageUrl ? title : "",
  };
}

function parseFallbackPosters(raw) {
  if (!raw) return BUILTIN_FALLBACK_POSTERS;
  const items = [];
  if (Array.isArray(raw)) {
    for (const entry of raw) {
      if (entry && typeof entry === "object") {
        const imageUrl = String(entry.image_url || "").trim();
        const title = String(entry.title || "").trim();
        const tmdbQuery = String(entry.tmdb_query || "").trim() || (!imageUrl && title ? title : "");
        if (imageUrl || title) {
          items.push({
            title: title || titleFromUrl(imageUrl),
            subtitle: String(entry.subtitle || "").trim(),
            image_url: imageUrl,
            tagline: String(entry.tagline || "").trim(),
            accent: String(entry.accent || "gold").trim() || "gold",
            tmdb_query: tmdbQuery,
          });
        }
      } else if (typeof entry === "string" && entry.trim()) {
        const parsed = parsePosterLine(entry.trim());
        if (parsed) items.push(parsed);
      }
    }
  } else {
    for (const rawLine of String(raw).split(/\r?\n/)) {
      const line = rawLine.trim();
      if (!line || line.startsWith("#")) continue;
      const parsed = parsePosterLine(line);
      if (parsed) items.push(parsed);
    }
  }
  return items.length > 0 ? items : BUILTIN_FALLBACK_POSTERS;
}

function formatEpisodeLabel(season, episode) {
  const parts = [];
  if (season !== null && season !== undefined && String(season).trim() !== "") {
    const s = String(season).trim();
    parts.push(/^\d+$/.test(s) ? `S${s.padStart(2, "0")}` : `S${s}`);
  }
  if (episode !== null && episode !== undefined && String(episode).trim() !== "") {
    const e = String(episode).trim();
    parts.push(/^\d+$/.test(e) ? `E${e.padStart(2, "0")}` : `E${e}`);
  }
  return parts.length > 0 ? parts.join(" · ") : null;
}

function extractBadgesFromPlayer(attrs) {
  const badges = [];
  const ct = attrs.media_content_type ? String(attrs.media_content_type).toLowerCase() : "";
  if (ct && CONTENT_TYPE_LABELS[ct]) {
    badges.push(CONTENT_TYPE_LABELS[ct]);
  }
  if (attrs.app_name && typeof attrs.app_name === "string" && attrs.app_name.trim()) {
    const appUpper = attrs.app_name.trim().toUpperCase();
    if (!badges.includes(appUpper)) {
      badges.push(appUpper);
    }
  }
  const hints = [];
  for (const key of [
    "video_resolution",
    "media_video_resolution",
    "video_codec",
    "audio_codec",
    "audio_channels",
    "media_content_id",
    "media_title",
    "source",
  ]) {
    if (attrs[key] !== null && attrs[key] !== undefined) {
      hints.push(String(attrs[key]));
    }
  }
  if (attrs.is_hdr === true) hints.push("HDR");
  const combined = hints.join(" ");
  for (const [pattern, label] of BADGE_PATTERNS) {
    if (pattern.test(combined) && !badges.includes(label)) {
      badges.push(label);
    }
  }
  return badges.slice(0, 5);
}

function formatTimecode(totalSeconds) {
  if (totalSeconds === null || totalSeconds === undefined || Number.isNaN(Number(totalSeconds))) {
    return "";
  }
  const clamped = Math.max(0, Math.floor(Number(totalSeconds)));
  const hours = Math.floor(clamped / 3600);
  const minutes = Math.floor((clamped % 3600) / 60);
  const seconds = clamped % 60;
  const pad = (n) => String(n).padStart(2, "0");
  if (hours > 0) {
    return `${hours}:${pad(minutes)}:${pad(seconds)}`;
  }
  return `${minutes}:${pad(seconds)}`;
}

function formatClock(date, use24h) {
  const hours = date.getHours();
  const minutes = String(date.getMinutes()).padStart(2, "0");
  if (use24h) {
    return `${String(hours).padStart(2, "0")}:${minutes}`;
  }
  const suffix = hours >= 12 ? "PM" : "AM";
  const h12 = hours % 12 || 12;
  return `${h12}:${minutes} ${suffix}`;
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function computeLivePosition(position, updatedAt, duration, isPlaying) {
  if (position === null || position === undefined || Number.isNaN(Number(position))) {
    return null;
  }
  let current = Number(position);
  if (isPlaying && updatedAt) {
    const parsed = Date.parse(updatedAt);
    if (!Number.isNaN(parsed)) {
      const elapsedSec = Math.max(0, (Date.now() - parsed) / 1000);
      current += elapsedSec;
    }
  }
  if (duration !== null && duration !== undefined && Number(duration) > 0) {
    current = Math.min(current, Number(duration));
  }
  return Math.max(0, current);
}

const CARD_STYLES = `
  :host {
    display: block;
    box-sizing: border-box;
    width: 100%;
    height: 100%;
    --cp-bg: #09090b;
    --cp-frame-bg: linear-gradient(145deg, #1b1b20 0%, #0d0d10 52%, #18171c 100%);
    --cp-frame-border: rgba(235, 200, 130, 0.28);
    --cp-frame-inner: rgba(255, 232, 185, 0.14);
    --cp-accent: #e5b869;
    --cp-accent-bright: #f7d996;
    --cp-accent-soft: rgba(229, 184, 105, 0.18);
    --cp-marquee-bg: linear-gradient(180deg, #171411 0%, #0f0d0b 100%);
    --cp-marquee-glow: rgba(240, 194, 108, 0.34);
    --cp-lightbox-glow: rgba(242, 198, 114, 0.24);
    --cp-text: #f7f4ec;
    --cp-text-muted: rgba(240, 233, 218, 0.72);
    --cp-progress-track: rgba(255, 255, 255, 0.18);
    --cp-live-dot: #4ade80;
    --cp-paused-dot: #f5b942;
    --cp-radius: 14px;
    --cp-inner-radius: 8px;
    font-family: "Cinzel", "Optima", "Didot", "Georgia", serif;
    color: var(--cp-text);
    -webkit-font-smoothing: antialiased;
  }

  :host([data-theme="crimson"]) {
    --cp-frame-bg: linear-gradient(145deg, #2b0f13 0%, #140608 55%, #240c10 100%);
    --cp-frame-border: rgba(232, 186, 112, 0.36);
    --cp-accent: #e8ba70;
    --cp-accent-bright: #fbe2aa;
    --cp-accent-soft: rgba(232, 186, 112, 0.22);
    --cp-marquee-bg: linear-gradient(180deg, #2a0a0e 0%, #160507 100%);
    --cp-marquee-glow: rgba(236, 148, 92, 0.42);
    --cp-lightbox-glow: rgba(212, 72, 72, 0.26);
  }

  :host([data-theme="noir"]) {
    --cp-frame-bg: linear-gradient(145deg, #1d1e22 0%, #090a0c 55%, #16171a 100%);
    --cp-frame-border: rgba(218, 224, 235, 0.24);
    --cp-frame-inner: rgba(255, 255, 255, 0.12);
    --cp-accent: #d4dae6;
    --cp-accent-bright: #ffffff;
    --cp-accent-soft: rgba(212, 218, 230, 0.16);
    --cp-marquee-bg: linear-gradient(180deg, #151619 0%, #0b0c0e 100%);
    --cp-marquee-glow: rgba(220, 230, 255, 0.25);
    --cp-lightbox-glow: rgba(210, 224, 250, 0.18);
  }

  :host([data-theme="minimal"]) {
    --cp-frame-bg: #050507;
    --cp-frame-border: rgba(255, 255, 255, 0.08);
    --cp-frame-inner: transparent;
    --cp-radius: 10px;
    --cp-inner-radius: 6px;
  }

  :host([data-glow="none"]) {
    --cp-lightbox-glow: transparent;
  }
  :host([data-glow="subtle"]) {
    --cp-lightbox-glow: rgba(242, 198, 114, 0.12);
  }
  :host([data-glow="strong"]) {
    --cp-lightbox-glow: rgba(242, 198, 114, 0.42);
  }

  .cinema-root {
    position: relative;
    width: 100%;
    height: 100%;
    min-height: 460px;
    display: flex;
    align-items: stretch;
    justify-content: center;
    background: var(--cp-bg);
    box-sizing: border-box;
    overflow: hidden;
  }

  .cinema-root.is-panel {
    height: 100%;
    min-height: var(--cp-panel-min-height, calc(100vh - var(--header-height, 56px)));
    padding: clamp(10px, 1.8vmin, 22px);
  }

  .cinema-root.is-card {
    aspect-ratio: var(--cp-aspect-ratio, 2 / 3);
    min-height: 420px;
    border-radius: var(--cp-radius);
  }

  :host([data-theme="minimal"]) .cinema-root.is-panel {
    padding: 0;
  }

  /* Outer backlit theater lightbox frame */
  .lightbox-frame {
    position: relative;
    width: 100%;
    height: 100%;
    display: flex;
    flex-direction: column;
    background: var(--cp-frame-bg);
    border-radius: var(--cp-radius);
    padding: clamp(8px, 1.2vmin, 14px);
    border: 1px solid var(--cp-frame-border);
    box-shadow:
      0 24px 60px rgba(0, 0, 0, 0.78),
      0 0 42px var(--cp-lightbox-glow),
      inset 0 1px 0 rgba(255, 255, 255, 0.12),
      inset 0 -1px 0 rgba(0, 0, 0, 0.65);
    box-sizing: border-box;
    overflow: hidden;
    user-select: none;
  }

  :host([data-theme="minimal"]) .lightbox-frame {
    padding: 0;
    border: none;
    border-radius: 0;
    box-shadow: none;
  }

  /* Marquee Header */
  .marquee-bar {
    position: relative;
    z-index: 4;
    flex: 0 0 auto;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: clamp(10px, 1.4vmin, 15px) clamp(14px, 2vmin, 22px);
    margin-bottom: clamp(8px, 1.1vmin, 12px);
    background: var(--cp-marquee-bg);
    border: 1px solid var(--cp-frame-border);
    border-radius: var(--cp-inner-radius);
    box-shadow:
      inset 0 0 24px rgba(0, 0, 0, 0.72),
      0 0 24px var(--cp-marquee-glow);
  }

  :host([data-theme="minimal"]) .marquee-bar {
    position: absolute;
    top: 14px;
    left: 14px;
    right: 14px;
    margin-bottom: 0;
    background: rgba(10, 10, 12, 0.56);
    backdrop-filter: blur(12px);
    -webkit-backdrop-filter: blur(12px);
    border-color: rgba(255, 255, 255, 0.14);
    box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
  }

  .marquee-bar.hidden {
    display: none;
  }

  .marquee-side {
    flex: 1 1 0;
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    font-size: clamp(10px, 1.15vmin, 13px);
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--cp-text-muted);
  }

  .marquee-side.right {
    justify-content: flex-end;
  }

  .status-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    flex-shrink: 0;
    background: var(--cp-accent);
    box-shadow: 0 0 10px var(--cp-accent);
  }

  .status-dot.playing {
    background: var(--cp-live-dot);
    box-shadow: 0 0 12px var(--cp-live-dot);
    animation: cp-pulse 2.2s ease-in-out infinite;
  }

  .status-dot.paused {
    background: var(--cp-paused-dot);
    box-shadow: 0 0 10px var(--cp-paused-dot);
  }

  @keyframes cp-pulse {
    0%, 100% { opacity: 1; transform: scale(1); }
    50% { opacity: 0.48; transform: scale(0.86); }
  }

  .marquee-title {
    flex: 0 1 auto;
    text-align: center;
    font-size: clamp(14px, 2.3vmin, 28px);
    font-weight: 700;
    letter-spacing: 0.28em;
    text-indent: 0.28em;
    text-transform: uppercase;
    color: var(--cp-accent-bright);
    text-shadow:
      0 0 14px var(--cp-marquee-glow),
      0 1px 2px rgba(0, 0, 0, 0.9);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .marquee-clock {
    font-variant-numeric: tabular-nums;
    font-weight: 600;
    letter-spacing: 0.1em;
    color: var(--cp-accent-bright);
    opacity: 0.9;
  }

  .marquee-room {
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  /* Recessed Poster Stage */
  .poster-stage {
    position: relative;
    flex: 1 1 auto;
    width: 100%;
    min-height: 0;
    border-radius: var(--cp-inner-radius);
    overflow: hidden;
    background: #070709;
    border: 1px solid var(--cp-frame-inner);
    box-shadow:
      inset 0 0 40px rgba(0, 0, 0, 0.68),
      0 0 26px var(--cp-lightbox-glow);
    cursor: pointer;
  }

  :host([data-theme="minimal"]) .poster-stage {
    border: none;
    border-radius: 0;
    box-shadow: none;
  }

  /* Subtle internal glass sheen + backlit rim */
  .poster-stage::after {
    content: "";
    position: absolute;
    inset: 0;
    z-index: 3;
    pointer-events: none;
    box-shadow:
      inset 0 0 0 1px rgba(255, 240, 200, 0.1),
      inset 0 0 36px rgba(245, 210, 140, 0.08);
    background: linear-gradient(
      135deg,
      rgba(255, 255, 255, 0.04) 0%,
      rgba(255, 255, 255, 0) 34%,
      rgba(0, 0, 0, 0) 70%,
      rgba(0, 0, 0, 0.22) 100%
    );
  }

  /* Crossfade layers */
  .poster-layer {
    position: absolute;
    inset: 0;
    z-index: 1;
    opacity: 0;
    transform: scale(1.02);
    transition: opacity 720ms cubic-bezier(0.22, 1, 0.36, 1),
                transform 900ms cubic-bezier(0.22, 1, 0.36, 1);
    overflow: hidden;
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .poster-layer.visible {
    opacity: 1;
    transform: scale(1);
    z-index: 2;
  }

  /* Blurred ambient backdrop (used for landscape / contain artwork) */
  .poster-backdrop {
    position: absolute;
    inset: -10%;
    width: 120%;
    height: 120%;
    object-fit: cover;
    filter: blur(28px) saturate(1.25) brightness(0.42);
    transform: scale(1.06);
    opacity: 0;
    transition: opacity 400ms ease;
    pointer-events: none;
  }

  .poster-layer.is-landscape .poster-backdrop,
  .poster-layer.is-contain .poster-backdrop {
    opacity: 1;
  }

  .poster-img:not([src]),
  .poster-backdrop:not([src]) {
    display: none;
  }

  /* Primary artwork image */
  .poster-img {
    position: relative;
    z-index: 2;
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: center center;
    display: block;
    transition: transform 600ms ease;
  }

  .poster-layer.is-landscape .poster-img {
    width: 90%;
    height: auto;
    max-height: 66%;
    object-fit: contain;
    border-radius: 10px;
    border: 1px solid rgba(255, 232, 185, 0.24);
    box-shadow:
      0 26px 64px rgba(0, 0, 0, 0.8),
      0 0 28px rgba(0, 0, 0, 0.5);
    margin-bottom: 10%;
  }

  .poster-layer.is-contain .poster-img {
    width: 100%;
    height: 100%;
    object-fit: contain;
  }

  /* Built-in Art Deco standby poster when no custom image URL is provided */
  .artdeco-poster {
    position: absolute;
    inset: 0;
    z-index: 2;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    padding: clamp(24px, 5vmin, 56px);
    box-sizing: border-box;
    background:
      radial-gradient(ellipse at 50% 24%, rgba(235, 188, 96, 0.22) 0%, rgba(16, 13, 11, 0.94) 58%, #070607 100%);
    opacity: 0;
    pointer-events: none;
    transition: opacity 650ms ease;
  }

  .artdeco-poster.visible {
    opacity: 1;
  }

  .artdeco-poster[data-accent="crimson"] {
    background:
      radial-gradient(ellipse at 50% 24%, rgba(196, 52, 62, 0.34) 0%, rgba(20, 8, 10, 0.95) 58%, #090406 100%);
  }

  .artdeco-poster[data-accent="amber"] {
    background:
      radial-gradient(ellipse at 50% 24%, rgba(224, 148, 62, 0.28) 0%, rgba(18, 13, 9, 0.95) 58%, #080605 100%);
  }

  .artdeco-border {
    position: relative;
    width: 100%;
    height: 100%;
    border: 1.5px solid rgba(229, 184, 105, 0.42);
    border-radius: 4px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: clamp(20px, 4vmin, 48px);
    box-sizing: border-box;
  }

  .artdeco-border::before {
    content: "";
    position: absolute;
    inset: 8px;
    border: 1px solid rgba(229, 184, 105, 0.22);
    pointer-events: none;
  }

  .artdeco-emblem {
    width: clamp(54px, 9vmin, 92px);
    height: clamp(54px, 9vmin, 92px);
    margin-bottom: clamp(16px, 3vmin, 28px);
    color: var(--cp-accent);
    opacity: 0.92;
    filter: drop-shadow(0 0 18px var(--cp-marquee-glow));
  }

  .artdeco-kicker {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    font-size: clamp(10px, 1.3vmin, 14px);
    letter-spacing: 0.34em;
    text-indent: 0.34em;
    text-transform: uppercase;
    color: var(--cp-accent);
    margin-bottom: clamp(10px, 2vmin, 18px);
  }

  .artdeco-headline {
    font-size: clamp(24px, 4.6vmin, 54px);
    font-weight: 700;
    line-height: 1.15;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    color: var(--cp-text);
    text-shadow: 0 4px 28px rgba(0, 0, 0, 0.8);
    max-width: 16ch;
    margin: 0 0 clamp(12px, 2vmin, 20px);
  }

  .artdeco-divider {
    width: clamp(80px, 18vmin, 160px);
    height: 1px;
    background: linear-gradient(90deg, transparent, var(--cp-accent), transparent);
    margin: 6px 0 clamp(14px, 2.2vmin, 22px);
  }

  .artdeco-sub {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    font-size: clamp(12px, 1.7vmin, 18px);
    letter-spacing: 0.12em;
    color: var(--cp-text-muted);
    margin: 0;
  }

  .artdeco-clock {
    margin-top: clamp(18px, 3.5vmin, 36px);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    font-size: clamp(20px, 3.2vmin, 34px);
    font-weight: 300;
    letter-spacing: 0.16em;
    font-variant-numeric: tabular-nums;
    color: var(--cp-accent-bright);
    opacity: 0.9;
  }

  .artdeco-clock.hidden {
    display: none;
  }

  /* Bottom Cinema Footer Overlay */
  .footer-scrim {
    position: absolute;
    left: 0;
    right: 0;
    bottom: 0;
    z-index: 4;
    padding: clamp(54px, 9vmin, 104px) clamp(16px, 2.8vmin, 30px) clamp(14px, 2.2vmin, 24px);
    background: linear-gradient(
      180deg,
      rgba(6, 6, 8, 0) 0%,
      rgba(6, 6, 8, 0.56) 36%,
      rgba(6, 6, 8, 0.88) 72%,
      rgba(6, 6, 8, 0.97) 100%
    );
    display: flex;
    flex-direction: column;
    gap: clamp(8px, 1.2vmin, 13px);
    pointer-events: none;
  }

  .footer-scrim.is-artdeco {
    background: linear-gradient(180deg, rgba(6, 6, 8, 0) 0%, rgba(6, 6, 8, 0.65) 100%);
    padding-top: 32px;
  }

  /* Multi-player Switcher Pills */
  .player-switcher {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    pointer-events: auto;
  }

  .player-switcher.hidden {
    display: none;
  }

  .player-pill {
    appearance: none;
    border: 1px solid rgba(255, 255, 255, 0.2);
    background: rgba(12, 12, 16, 0.72);
    backdrop-filter: blur(8px);
    -webkit-backdrop-filter: blur(8px);
    color: var(--cp-text-muted);
    border-radius: 999px;
    padding: 5px 12px;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    font-size: clamp(10px, 1.15vmin, 12px);
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    display: inline-flex;
    align-items: center;
    gap: 6px;
    cursor: pointer;
    transition: all 180ms ease;
  }

  .player-pill:hover {
    border-color: var(--cp-accent);
    color: var(--cp-text);
  }

  .player-pill.active {
    background: var(--cp-accent-soft);
    border-color: var(--cp-accent);
    color: var(--cp-accent-bright);
    box-shadow: 0 0 14px var(--cp-marquee-glow);
  }

  .player-pill .pill-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: currentColor;
  }

  /* Title & Subtitle */
  .meta-block {
    display: flex;
    flex-direction: column;
    gap: 4px;
    min-width: 0;
  }

  .meta-block.hidden {
    display: none;
  }

  .movie-title {
    margin: 0;
    font-size: clamp(19px, 3.1vmin, 38px);
    font-weight: 700;
    line-height: 1.12;
    letter-spacing: 0.04em;
    color: var(--cp-text);
    text-shadow: 0 2px 14px rgba(0, 0, 0, 0.88);
    overflow: hidden;
    display: -webkit-box;
    -webkit-line-clamp: 2;
    -webkit-box-orient: vertical;
  }

  .movie-subtitle {
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    font-size: clamp(12px, 1.55vmin, 17px);
    font-weight: 400;
    letter-spacing: 0.04em;
    color: var(--cp-text-muted);
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  .movie-tagline {
    margin: 2px 0 0;
    font-family: "Georgia", "Times New Roman", serif;
    font-style: italic;
    font-size: clamp(11px, 1.35vmin, 15px);
    letter-spacing: 0.03em;
    color: var(--cp-accent-bright);
    opacity: 0.86;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }

  /* Cinema Spec Badges */
  .badges-row {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px;
  }

  .badges-row.hidden {
    display: none;
  }

  .cinema-badge {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    font-size: clamp(9px, 1.05vmin, 11px);
    font-weight: 700;
    letter-spacing: 0.14em;
    text-transform: uppercase;
    padding: 3px 8px;
    border-radius: 4px;
    border: 1px solid rgba(229, 184, 105, 0.42);
    color: var(--cp-accent-bright);
    background: rgba(14, 12, 10, 0.62);
  }

  .cinema-badge.is-secondary {
    border-color: rgba(255, 255, 255, 0.22);
    color: var(--cp-text-muted);
  }

  /* Live Progress Bar */
  .progress-section {
    display: flex;
    flex-direction: column;
    gap: 5px;
    margin-top: 2px;
  }

  .progress-section.hidden {
    display: none;
  }

  .progress-track {
    position: relative;
    width: 100%;
    height: 4px;
    border-radius: 999px;
    background: var(--cp-progress-track);
    overflow: hidden;
  }

  .progress-fill {
    height: 100%;
    width: 0%;
    border-radius: 999px;
    background: linear-gradient(90deg, var(--cp-accent) 0%, var(--cp-accent-bright) 100%);
    box-shadow: 0 0 10px var(--cp-marquee-glow);
    transition: width 350ms linear;
  }

  .progress-times {
    display: flex;
    justify-content: space-between;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    font-size: clamp(10px, 1.15vmin, 12px);
    font-variant-numeric: tabular-nums;
    letter-spacing: 0.06em;
    color: var(--cp-text-muted);
  }

  /* Fallback Slide Dots */
  .fallback-dots {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 7px;
    pointer-events: auto;
    padding-top: 2px;
  }

  .fallback-dots.hidden {
    display: none;
  }

  .fallback-dot {
    width: 7px;
    height: 7px;
    border-radius: 999px;
    background: rgba(255, 255, 255, 0.28);
    transition: all 260ms ease;
    cursor: pointer;
    border: none;
    padding: 0;
  }

  .fallback-dot.active {
    width: 22px;
    background: var(--cp-accent-bright);
    box-shadow: 0 0 10px var(--cp-marquee-glow);
  }

  /* Optional Playback Controls Overlay */
  .controls-bar {
    position: absolute;
    top: 50%;
    left: 50%;
    transform: translate(-50%, -50%);
    z-index: 5;
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 12px 18px;
    border-radius: 999px;
    background: rgba(10, 10, 14, 0.78);
    backdrop-filter: blur(14px);
    -webkit-backdrop-filter: blur(14px);
    border: 1px solid var(--cp-frame-border);
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.7);
    opacity: 0;
    pointer-events: none;
    transition: opacity 220ms ease;
  }

  .controls-bar.visible {
    opacity: 1;
    pointer-events: auto;
  }

  .ctrl-btn {
    appearance: none;
    border: 1px solid rgba(255, 255, 255, 0.16);
    background: rgba(255, 255, 255, 0.06);
    color: var(--cp-text);
    width: 44px;
    height: 44px;
    border-radius: 50%;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    transition: all 150ms ease;
  }

  .ctrl-btn.primary {
    width: 54px;
    height: 54px;
    border-color: var(--cp-accent);
    background: var(--cp-accent-soft);
    color: var(--cp-accent-bright);
  }

  .ctrl-btn:hover {
    transform: scale(1.06);
    border-color: var(--cp-accent-bright);
  }

  .ctrl-btn svg {
    width: 22px;
    height: 22px;
    fill: currentColor;
  }

  .empty-warning {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    text-align: center;
    padding: 32px;
    color: var(--cp-text-muted);
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    gap: 8px;
  }

  @media (max-width: 520px) {
    .marquee-side {
      display: none;
    }
    .marquee-bar {
      justify-content: center;
    }
  }
`;

class CinemaPosterCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = { ...DEFAULT_CONFIG };
    this._hass = null;
    this._rendered = false;
    this._activeSlot = 0; // 0 or 1 for smooth crossfade
    this._currentPosterUrl = null;
    this._currentSnapshot = null;
    this._tickTimer = null;
    this._localFallbackTimer = null;
    this._localFallbackIndex = 0;
    this._localPinnedPlayer = null;
    this._hasCustomFallbacks = false;
    this._parsedFallbacks = BUILTIN_FALLBACK_POSTERS;
    this._tmdbCache = new Map();
    this._tmdbInFlight = new Set();
    this._tmdbUpcoming = null;
    this._tmdbUpcomingFetched = false;
    this._controlsVisible = false;
    this._controlsHideTimer = null;
  }

  static getConfigElement() {
    return document.createElement("cinema-poster-card-editor");
  }

  static getStubConfig(hass) {
    let detectedEntity = "";
    if (hass && hass.states) {
      const playerIds = Object.keys(hass.states)
        .filter((id) => id.startsWith("media_player."))
        .sort();
      const activePlayer = playerIds.find((id) => {
        const st = hass.states[id]?.state;
        return st === "playing" || st === "paused";
      });
      if (activePlayer) {
        detectedEntity = activePlayer;
      } else if (playerIds.length > 0) {
        detectedEntity = playerIds[0];
      } else {
        const sensorMatch = Object.keys(hass.states).find((id) => {
          if (!id.startsWith("sensor.")) return false;
          const attrs = hass.states[id]?.attributes || {};
          return "marquee_text" in attrs && "configured_players" in attrs;
        });
        if (sensorMatch) {
          detectedEntity = sensorMatch;
        }
      }
    }
    return {
      type: "custom:cinema-poster-card",
      entity: detectedEntity || "media_player.living_room",
      theme: "classic",
      panel_mode: true,
      poster_fit: "auto",
      show_marquee: true,
      show_progress: true,
      show_badges: true,
      show_clock: "standby",
      glow_intensity: "medium",
    };
  }

  setConfig(config) {
    if (!config) {
      throw new Error("Invalid configuration for cinema-poster-card");
    }
    if (!config.entity && (!Array.isArray(config.media_players) || config.media_players.length === 0)) {
      throw new Error(
        "Configure 'entity' (a media_player.* or Cinema Poster sensor.*) or 'media_players'."
      );
    }

    this._config = {
      ...DEFAULT_CONFIG,
      ...config,
    };

    const rawFallbacks = this._config.fallback_posters;
    this._hasCustomFallbacks = Boolean(
      Array.isArray(rawFallbacks)
        ? rawFallbacks.length > 0
        : String(rawFallbacks || "").trim().length > 0
    );
    this._parsedFallbacks = this._hasCustomFallbacks
      ? parseFallbackPosters(rawFallbacks)
      : this._tmdbUpcoming && this._tmdbUpcoming.length > 0
        ? this._tmdbUpcoming
        : BUILTIN_FALLBACK_POSTERS;
    if (this._localFallbackIndex >= this._parsedFallbacks.length) {
      this._localFallbackIndex = 0;
    }

    this._applyHostAttributes();
    if (this.isConnected) {
      this._startFallbackTimer();
    }
    if (this._rendered) {
      this._updateView();
    }
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._rendered) {
      this._renderSkeleton();
    }
    this._updateView();
  }

  getCardSize() {
    return this._config.panel_mode ? 10 : 7;
  }

  connectedCallback() {
    if (!this._rendered) {
      this._renderSkeleton();
    }
    this._startTicker();
    this._startFallbackTimer();
    if (this._hass) {
      this._updateView();
    }
  }

  disconnectedCallback() {
    this._stopTicker();
    this._stopFallbackTimer();
    if (this._controlsHideTimer) {
      clearTimeout(this._controlsHideTimer);
      this._controlsHideTimer = null;
    }
  }

  _applyHostAttributes() {
    this.setAttribute("data-theme", this._config.theme || "classic");
    this.setAttribute("data-glow", this._config.glow_intensity || "medium");
    if (this._config.aspect_ratio) {
      this.style.setProperty("--cp-aspect-ratio", this._config.aspect_ratio);
    }
  }

  _startTicker() {
    this._stopTicker();
    this._tickTimer = window.setInterval(() => {
      this._updateDynamicTimers();
    }, 1000);
  }

  _stopTicker() {
    if (this._tickTimer !== null) {
      window.clearInterval(this._tickTimer);
      this._tickTimer = null;
    }
  }

  _startFallbackTimer() {
    this._stopFallbackTimer();
    const intervalSec = Number(this._config.fallback_interval ?? 30);
    if (intervalSec <= 0 || this._parsedFallbacks.length <= 1) {
      return;
    }
    this._localFallbackTimer = window.setInterval(() => {
      if (this._currentSnapshot?.source === "direct" && this._currentSnapshot?.mode === "idle") {
        this._localFallbackIndex =
          (this._localFallbackIndex + 1) % this._parsedFallbacks.length;
        this._updateView();
      }
    }, Math.max(5, intervalSec) * 1000);
  }

  _stopFallbackTimer() {
    if (this._localFallbackTimer !== null) {
      window.clearInterval(this._localFallbackTimer);
      this._localFallbackTimer = null;
    }
  }

  _renderSkeleton() {
    this._applyHostAttributes();
    this.shadowRoot.innerHTML = `
      <style>${CARD_STYLES}</style>
      <div class="cinema-root" id="root">
        <div class="lightbox-frame">
          <header class="marquee-bar" id="marqueeBar">
            <div class="marquee-side left">
              <span class="status-dot" id="statusDot"></span>
              <span class="marquee-room" id="marqueeRoom"></span>
            </div>
            <div class="marquee-title" id="marqueeTitle">NOW SHOWING</div>
            <div class="marquee-side right">
              <span class="marquee-clock" id="marqueeClock"></span>
            </div>
          </header>

          <main class="poster-stage" id="posterStage">
            <div class="poster-layer" id="slot0">
              <img class="poster-backdrop" alt="" aria-hidden="true" />
              <img class="poster-img" alt="Movie Poster" />
            </div>
            <div class="poster-layer" id="slot1">
              <img class="poster-backdrop" alt="" aria-hidden="true" />
              <img class="poster-img" alt="Movie Poster" />
            </div>

            <div class="artdeco-poster" id="artdecoPoster" data-accent="gold">
              <div class="artdeco-border">
                <svg class="artdeco-emblem" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
                  <circle cx="32" cy="32" r="28" stroke="currentColor" stroke-width="1.6"/>
                  <circle cx="32" cy="32" r="22" stroke="currentColor" stroke-width="0.9" stroke-dasharray="3 3"/>
                  <polygon points="32,12 36.8,24.8 50.5,25.5 39.8,34 43.4,47.2 32,39.6 20.6,47.2 24.2,34 13.5,25.5 27.2,24.8" stroke="currentColor" stroke-width="1.5" fill="rgba(229,184,105,0.14)"/>
                </svg>
                <div class="artdeco-kicker" id="artdecoKicker">HOME THEATER LIGHTBOX</div>
                <h2 class="artdeco-headline" id="artdecoHeadline">COMING SOON</h2>
                <div class="artdeco-divider"></div>
                <p class="artdeco-sub" id="artdecoSub">Start playback on any media player</p>
                <div class="artdeco-clock" id="artdecoClock"></div>
              </div>
            </div>

            <div class="controls-bar" id="controlsBar">
              <button class="ctrl-btn" id="btnPrev" type="button" aria-label="Previous">
                <svg viewBox="0 0 24 24"><path d="M6 6h2v12H6zm3.5 6l8.5 6V6z"/></svg>
              </button>
              <button class="ctrl-btn primary" id="btnPlayPause" type="button" aria-label="Play or Pause">
                <svg viewBox="0 0 24 24" id="iconPlayPause"><path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/></svg>
              </button>
              <button class="ctrl-btn" id="btnNext" type="button" aria-label="Next">
                <svg viewBox="0 0 24 24"><path d="M6 18l8.5-6L6 6v12zM16 6v12h2V6h-2z"/></svg>
              </button>
            </div>

            <footer class="footer-scrim" id="footerScrim">
              <div class="player-switcher hidden" id="playerSwitcher"></div>
              <div class="meta-block" id="metaBlock">
                <h1 class="movie-title" id="movieTitle"></h1>
                <p class="movie-subtitle" id="movieSubtitle"></p>
                <p class="movie-tagline" id="movieTagline"></p>
              </div>
              <div class="badges-row hidden" id="badgesRow"></div>
              <div class="progress-section hidden" id="progressSection">
                <div class="progress-track">
                  <div class="progress-fill" id="progressFill"></div>
                </div>
                <div class="progress-times">
                  <span id="timeElapsed">0:00</span>
                  <span id="timeTotal">0:00</span>
                </div>
              </div>
              <div class="fallback-dots hidden" id="fallbackDots"></div>
            </footer>
          </main>
        </div>
      </div>
    `;

    this.$ = {
      root: this.shadowRoot.getElementById("root"),
      marqueeBar: this.shadowRoot.getElementById("marqueeBar"),
      statusDot: this.shadowRoot.getElementById("statusDot"),
      marqueeRoom: this.shadowRoot.getElementById("marqueeRoom"),
      marqueeTitle: this.shadowRoot.getElementById("marqueeTitle"),
      marqueeClock: this.shadowRoot.getElementById("marqueeClock"),
      posterStage: this.shadowRoot.getElementById("posterStage"),
      slots: [
        this.shadowRoot.getElementById("slot0"),
        this.shadowRoot.getElementById("slot1"),
      ],
      artdecoPoster: this.shadowRoot.getElementById("artdecoPoster"),
      artdecoKicker: this.shadowRoot.getElementById("artdecoKicker"),
      artdecoHeadline: this.shadowRoot.getElementById("artdecoHeadline"),
      artdecoSub: this.shadowRoot.getElementById("artdecoSub"),
      artdecoClock: this.shadowRoot.getElementById("artdecoClock"),
      controlsBar: this.shadowRoot.getElementById("controlsBar"),
      btnPrev: this.shadowRoot.getElementById("btnPrev"),
      btnPlayPause: this.shadowRoot.getElementById("btnPlayPause"),
      btnNext: this.shadowRoot.getElementById("btnNext"),
      iconPlayPause: this.shadowRoot.getElementById("iconPlayPause"),
      footerScrim: this.shadowRoot.getElementById("footerScrim"),
      playerSwitcher: this.shadowRoot.getElementById("playerSwitcher"),
      metaBlock: this.shadowRoot.getElementById("metaBlock"),
      movieTitle: this.shadowRoot.getElementById("movieTitle"),
      movieSubtitle: this.shadowRoot.getElementById("movieSubtitle"),
      movieTagline: this.shadowRoot.getElementById("movieTagline"),
      badgesRow: this.shadowRoot.getElementById("badgesRow"),
      progressSection: this.shadowRoot.getElementById("progressSection"),
      progressFill: this.shadowRoot.getElementById("progressFill"),
      timeElapsed: this.shadowRoot.getElementById("timeElapsed"),
      timeTotal: this.shadowRoot.getElementById("timeTotal"),
      fallbackDots: this.shadowRoot.getElementById("fallbackDots"),
    };

    // Wire image load/error handlers on both crossfade slots
    this.$.slots.forEach((slotEl) => {
      const mainImg = slotEl.querySelector(".poster-img");
      mainImg.addEventListener("load", () => {
        this._applyPosterFitClass(slotEl, mainImg);
      });
      mainImg.addEventListener("error", () => {
        slotEl.classList.remove("visible");
        this._showArtDecoFallback(true, this._currentSnapshot);
      });
    });

    // Stage click interaction
    this.$.posterStage.addEventListener("click", (ev) => {
      if (ev.target.closest(".player-switcher, .controls-bar, .fallback-dots")) {
        return;
      }
      this._handleStageTap();
    });

    // Playback control buttons
    this.$.btnPrev.addEventListener("click", (ev) => {
      ev.stopPropagation();
      this._callPlayerService("media_previous_track");
    });
    this.$.btnPlayPause.addEventListener("click", (ev) => {
      ev.stopPropagation();
      this._callPlayerService("media_play_pause");
    });
    this.$.btnNext.addEventListener("click", (ev) => {
      ev.stopPropagation();
      this._callPlayerService("media_next_track");
    });

    this._rendered = true;
  }

  _requestTmdbLookup(cacheKey, payload) {
    if (
      !this._hass ||
      typeof this._hass.callWS !== "function" ||
      this._config.tmdb_mode === "never"
    ) {
      return;
    }
    if (this._tmdbCache.has(cacheKey) || this._tmdbInFlight.has(cacheKey)) {
      return;
    }
    this._tmdbInFlight.add(cacheKey);
    this._hass
      .callWS({
        type: "cinema_poster/lookup",
        ...payload,
      })
      .then((resp) => {
        this._tmdbCache.set(cacheKey, resp || { enabled: false, result: null });
        this._updateView();
      })
      .catch(() => {
        this._tmdbCache.set(cacheKey, { enabled: false, result: null });
      })
      .finally(() => {
        this._tmdbInFlight.delete(cacheKey);
      });
  }

  _requestTmdbUpcomingIfNeeded() {
    if (
      this._hasCustomFallbacks ||
      this._tmdbUpcomingFetched ||
      this._config.tmdb_mode === "never" ||
      !this._hass ||
      typeof this._hass.callWS !== "function"
    ) {
      return;
    }
    this._tmdbUpcomingFetched = true;
    this._hass
      .callWS({
        type: "cinema_poster/upcoming",
        limit: 10,
      })
      .then((resp) => {
        if (resp && resp.enabled && Array.isArray(resp.posters) && resp.posters.length > 0) {
          this._tmdbUpcoming = resp.posters;
          if (!this._hasCustomFallbacks) {
            this._parsedFallbacks = resp.posters;
            this._localFallbackIndex = 0;
            this._startFallbackTimer();
            this._updateView();
          }
        }
      })
      .catch(() => {
        // Ignore if backend integration or TMDB isn't enabled
      });
  }

  _resolveCustomFallbacksViaTmdb() {
    if (
      !this._hasCustomFallbacks ||
      this._config.tmdb_mode === "never" ||
      !this._hass ||
      typeof this._hass.callWS !== "function"
    ) {
      return;
    }

    for (const slide of this._parsedFallbacks) {
      const query = String(slide.tmdb_query || "").trim();
      if (!query || slide.image_url) continue;

      const cacheKey = `fallback:${query.toLowerCase()}`;
      if (this._tmdbCache.has(cacheKey)) {
        const resp = this._tmdbCache.get(cacheKey);
        const meta = resp?.result;
        if (resp?.enabled && meta && meta.poster_url) {
          slide.image_url = meta.poster_url;
          if (meta.title) slide.title = meta.title;
          if (!slide.subtitle || slide.subtitle.startsWith("Coming Soon")) {
            const bits = [
              meta.release_year,
              meta.runtime,
              meta.rating ? `★ ${Number(meta.rating).toFixed(1)}` : null,
            ].filter(Boolean);
            if (bits.length > 0) slide.subtitle = bits.join(" · ");
          }
          if (!slide.tagline && meta.tagline) {
            slide.tagline = meta.tagline;
          }
        }
      } else {
        this._requestTmdbLookup(cacheKey, { title: query });
      }
    }
  }

  _extractSnapshot() {
    if (!this._hass || !this._hass.states) {
      return null;
    }

    const configuredEntity = String(this._config.entity || "").trim();

    // Mode 1: Connected to a Cinema Poster integration sensor (multi-player priority)
    if (configuredEntity && configuredEntity.startsWith("sensor.")) {
      const sensorState = this._hass.states[configuredEntity];
      if (sensorState) {
        const a = sensorState.attributes || {};
        const mode = a.mode || sensorState.state || "idle";
        return {
          source: "sensor",
          mode,
          marqueeText:
            (mode === "playing" && this._config.marquee_playing) ||
            (mode === "paused" && this._config.marquee_paused) ||
            (mode === "idle" && this._config.marquee_idle) ||
            a.marquee_text ||
            (mode === "playing" ? "NOW SHOWING" : mode === "paused" ? "INTERMISSION" : "COMING SOON"),
          title: a.title || "",
          subtitle: a.subtitle || "",
          tagline: a.tagline || "",
          posterUrl: a.poster_url || a.entity_picture || null,
          playerEntityId: a.player_entity_id || null,
          playerName: a.player_name || "",
          playerState: a.player_state || mode,
          duration: a.media_duration ?? null,
          position: a.media_position ?? null,
          positionUpdatedAt: a.media_position_updated_at ?? null,
          badges: Array.isArray(a.badges) ? a.badges : [],
          activePlayers: Array.isArray(a.active_players) ? a.active_players : [],
          fallbackIndex: Number(a.fallback_index ?? 0),
          fallbackCount: Number(a.fallback_count ?? 0),
          fallbackAccent: a.fallback_accent || "gold",
          entryId: a.entry_id || null,
        };
      }
    }

    // Mode 2: Single media_player entity (entity: media_player.xxx) or direct media_players list
    const playerIds =
      configuredEntity && !configuredEntity.startsWith("sensor.")
        ? [configuredEntity]
        : Array.isArray(this._config.media_players)
          ? this._config.media_players
          : [];

    const includePaused = this._config.include_paused !== false;
    const activeStates = [];

    for (const id of playerIds) {
      const st = this._hass.states[id];
      if (!st) continue;
      if (st.state === "playing" || st.state === "buffering") {
        activeStates.push(st);
      } else if (includePaused && st.state === "paused") {
        activeStates.push(st);
      }
    }

    let chosen = null;
    if (this._localPinnedPlayer) {
      chosen = activeStates.find((s) => s.entity_id === this._localPinnedPlayer) || null;
      if (!chosen) {
        this._localPinnedPlayer = null;
      }
    }
    if (!chosen) {
      chosen =
        activeStates.find((s) => s.state === "playing" || s.state === "buffering") ||
        activeStates[0] ||
        null;
    }

    if (!chosen) {
      this._resolveCustomFallbacksViaTmdb();
      this._requestTmdbUpcomingIfNeeded();
      const fallbacks = this._parsedFallbacks || BUILTIN_FALLBACK_POSTERS;
      const count = fallbacks.length;
      const idx = count > 0 ? this._localFallbackIndex % count : 0;
      const slide = count > 0 ? fallbacks[idx] : BUILTIN_FALLBACK_POSTERS[0];
      const imageUrl = slide.image_url || null;

      // Show the bound room/player name in the marquee standby label if single-player
      const boundState = playerIds.length === 1 ? this._hass.states[playerIds[0]] : null;
      const boundName = boundState?.attributes?.friendly_name || "";

      return {
        source: "direct",
        mode: "idle",
        marqueeText: this._config.marquee_idle || "COMING SOON",
        title: slide.title || "COMING SOON",
        subtitle: slide.subtitle || (boundName ? `${boundName} · Standby` : ""),
        tagline: slide.tagline || (boundName ? boundName.toUpperCase() : "HOME THEATER LIGHTBOX"),
        posterUrl: imageUrl,
        playerEntityId: playerIds.length === 1 ? playerIds[0] : null,
        playerName: boundName,
        playerState: boundState?.state || "idle",
        duration: null,
        position: null,
        positionUpdatedAt: null,
        badges: imageUrl ? ["COMING SOON"] : [],
        activePlayers: [],
        fallbackIndex: idx,
        fallbackCount: count,
        fallbackAccent: slide.accent || "gold",
        entryId: null,
      };
    }

    const attrs = chosen.attributes || {};
    const isPlaying = chosen.state === "playing" || chosen.state === "buffering";
    const mode = isPlaying ? "playing" : "paused";
    const series = attrs.media_series_title;
    const mediaTitle = attrs.media_title;
    const episodeLabel = formatEpisodeLabel(attrs.media_season, attrs.media_episode);
    const artist = attrs.media_artist;
    const album = attrs.media_album_name;
    const friendlyName = attrs.friendly_name || chosen.entity_id;

    let title = "";
    let subtitle = "";
    if (series) {
      title = String(series);
      subtitle = [episodeLabel, mediaTitle].filter(Boolean).join(" — ");
    } else if (mediaTitle) {
      title = String(mediaTitle);
      if (artist && album) {
        subtitle = `${artist} · ${album}`;
      } else if (artist) {
        subtitle = String(artist);
      } else if (album) {
        subtitle = String(album);
      } else {
        subtitle = String(friendlyName);
      }
    } else {
      title = String(attrs.app_name || friendlyName);
      subtitle = attrs.app_name ? String(friendlyName) : "";
    }

    const badges = extractBadgesFromPlayer(attrs);
    let posterUrl = attrs.entity_picture || attrs.entity_picture_local || null;
    let tagline = "";

    // Optional server-side TMDB theatrical poster enrichment via HA WebSocket API
    const cardTmdbMode = this._config.tmdb_mode || "auto";
    if (cardTmdbMode !== "never" && (series || mediaTitle)) {
      const ct = attrs.media_content_type ? String(attrs.media_content_type) : "";
      const cacheKey = `${ct.toLowerCase()}:${String(series || mediaTitle).trim().toLowerCase()}`;
      if (this._tmdbCache.has(cacheKey)) {
        const tmdbResp = this._tmdbCache.get(cacheKey);
        const meta = tmdbResp?.result;
        if (tmdbResp?.enabled && meta) {
          const effectiveMode =
            cardTmdbMode === "auto"
              ? tmdbResp.poster_mode || "prefer_tmdb"
              : cardTmdbMode === "prefer"
                ? "prefer_tmdb"
                : "fallback_only";

          const shouldUseTmdbPoster =
            Boolean(meta.poster_url) &&
            (effectiveMode === "prefer_tmdb" ||
              (effectiveMode === "fallback_only" && !posterUrl));

          if (shouldUseTmdbPoster) {
            posterUrl = meta.poster_url;
          }
          if (meta.tagline) {
            tagline = String(meta.tagline);
          }
          const extraBadges = [
            meta.release_year,
            meta.rating ? `★ ${Number(meta.rating).toFixed(1)}` : null,
            meta.runtime,
          ];
          for (const b of extraBadges) {
            if (b && !badges.includes(b)) {
              badges.push(b);
            }
          }
        }
      } else {
        const payload = {};
        if (mediaTitle) payload.title = String(mediaTitle);
        if (series) payload.series_title = String(series);
        if (ct) payload.content_type = ct;
        this._requestTmdbLookup(cacheKey, payload);
      }
    }

    return {
      source: "direct",
      mode,
      marqueeText: isPlaying
        ? this._config.marquee_playing || "NOW SHOWING"
        : this._config.marquee_paused || "INTERMISSION",
      title,
      subtitle,
      tagline,
      posterUrl,
      playerEntityId: chosen.entity_id,
      playerName: friendlyName,
      playerState: chosen.state,
      duration: attrs.media_duration ?? null,
      position: attrs.media_position ?? null,
      positionUpdatedAt: attrs.media_position_updated_at ?? null,
      badges: badges.slice(0, 7),
      activePlayers: activeStates.map((s) => ({
        entity_id: s.entity_id,
        name: s.attributes?.friendly_name || s.entity_id,
        state: s.state,
      })),
      fallbackIndex: this._localFallbackIndex,
      fallbackCount: (this._parsedFallbacks || BUILTIN_FALLBACK_POSTERS).length,
      fallbackAccent: "gold",
      entryId: null,
    };
  }

  _updateView() {
    if (!this._rendered) return;
    const snap = this._extractSnapshot();
    this._currentSnapshot = snap;

    // Panel vs regular card sizing
    this.$.root.classList.toggle("is-panel", Boolean(this._config.panel_mode));
    this.$.root.classList.toggle("is-card", !this._config.panel_mode);

    if (!snap) return;

    const isIdle = snap.mode === "idle";
    const isPlaying = snap.mode === "playing";
    const hasPosterImage = Boolean(snap.posterUrl);

    // 1. Marquee Header
    this.$.marqueeBar.classList.toggle("hidden", !this._config.show_marquee);
    this.$.marqueeTitle.textContent = snap.marqueeText;
    this.$.statusDot.className = `status-dot ${snap.mode}`;
    this.$.marqueeRoom.textContent = isIdle
      ? snap.playerName || "STANDBY"
      : snap.playerName || "";

    // 2. Poster Artwork / Art Deco Fallback
    if (hasPosterImage) {
      this._showArtDecoFallback(false);
      this._transitionPosterImage(snap.posterUrl, snap.title);
    } else {
      this._currentPosterUrl = null;
      this.$.slots.forEach((slotEl) => slotEl.classList.remove("visible"));
      this._showArtDecoFallback(true, snap);
    }

    // 3. Footer Metadata
    const showArtDeco = !hasPosterImage;
    this.$.footerScrim.classList.toggle("is-artdeco", showArtDeco);
    this.$.metaBlock.classList.toggle("hidden", showArtDeco);

    if (!showArtDeco) {
      this.$.movieTitle.textContent = snap.title || "";
      this.$.movieSubtitle.textContent = snap.subtitle || "";
      this.$.movieSubtitle.style.display = snap.subtitle ? "" : "none";
      const showTagline = Boolean(this._config.show_tagline !== false && snap.tagline);
      this.$.movieTagline.textContent = showTagline ? snap.tagline : "";
      this.$.movieTagline.style.display = showTagline ? "" : "none";
    }

    // 4. Badges Row
    const badges = [];
    if (this._config.show_badges && !showArtDeco) {
      snap.badges.forEach((b) => badges.push({ label: b, secondary: false }));
      if (!isIdle && snap.mode === "paused") {
        badges.push({ label: "PAUSED", secondary: false });
      }
      if (!isIdle && snap.playerName && snap.activePlayers.length <= 1) {
        badges.push({ label: snap.playerName, secondary: true });
      }
    }

    if (badges.length > 0) {
      this.$.badgesRow.classList.remove("hidden");
      this.$.badgesRow.innerHTML = badges
        .map(
          (b) =>
            `<span class="cinema-badge${b.secondary ? " is-secondary" : ""}">${escapeHtml(
              b.label
            )}</span>`
        )
        .join("");
    } else {
      this.$.badgesRow.classList.add("hidden");
      this.$.badgesRow.innerHTML = "";
    }

    // 5. Multi-player Switcher Pills (only when 2+ players are active)
    if (
      this._config.show_player_switcher &&
      !isIdle &&
      snap.activePlayers.length > 1
    ) {
      this.$.playerSwitcher.classList.remove("hidden");
      this.$.playerSwitcher.innerHTML = snap.activePlayers
        .map((p) => {
          const isCurrent = p.entity_id === snap.playerEntityId;
          return `<button type="button" class="player-pill${
            isCurrent ? " active" : ""
          }" data-entity="${escapeHtml(p.entity_id)}">
            <span class="pill-dot"></span>
            <span>${escapeHtml(p.name)}</span>
          </button>`;
        })
        .join("");

      this.$.playerSwitcher.querySelectorAll(".player-pill").forEach((btn) => {
        btn.addEventListener("click", (ev) => {
          ev.stopPropagation();
          const entityId = btn.getAttribute("data-entity");
          if (entityId) {
            this._selectPlayer(entityId);
          }
        });
      });
    } else {
      this.$.playerSwitcher.classList.add("hidden");
      this.$.playerSwitcher.innerHTML = "";
    }

    // 6. Standby Fallback Dots
    if (isIdle && snap.fallbackCount > 1) {
      this.$.fallbackDots.classList.remove("hidden");
      const dots = [];
      for (let i = 0; i < snap.fallbackCount; i++) {
        dots.push(
          `<button type="button" class="fallback-dot${
            i === snap.fallbackIndex ? " active" : ""
          }" aria-label="Next poster"></button>`
        );
      }
      this.$.fallbackDots.innerHTML = dots.join("");
      this.$.fallbackDots.querySelectorAll(".fallback-dot").forEach((dot) => {
        dot.addEventListener("click", (ev) => {
          ev.stopPropagation();
          this._nextFallback();
        });
      });
    } else {
      this.$.fallbackDots.classList.add("hidden");
      this.$.fallbackDots.innerHTML = "";
    }

    // 7. Play/Pause icon state for controls overlay
    this.$.iconPlayPause.innerHTML = isPlaying
      ? '<path d="M6 19h4V5H6v14zm8-14v14h4V5h-4z"/>'
      : '<path d="M8 5v14l11-7z"/>';

    if (isIdle) {
      this._setControlsVisible(false);
    } else if (this._config.show_controls) {
      this._setControlsVisible(true);
    }

    // 8. Clock & live progress bar
    this._updateDynamicTimers();
  }

  _showArtDecoFallback(visible, snap = null) {
    this.$.artdecoPoster.classList.toggle("visible", visible);
    if (visible && snap) {
      this.$.artdecoPoster.setAttribute("data-accent", snap.fallbackAccent || "gold");
      this.$.artdecoKicker.textContent = snap.tagline || "HOME THEATER LIGHTBOX";
      this.$.artdecoHeadline.textContent = snap.title || "COMING SOON";
      this.$.artdecoSub.textContent = snap.subtitle || "Start playback on any media player";
    }
  }

  _transitionPosterImage(url, altText) {
    if (url === this._currentPosterUrl) {
      // Ensure active slot stays visible and reflects poster_fit setting
      const activeSlotEl = this.$.slots[this._activeSlot];
      const activeImg = activeSlotEl.querySelector(".poster-img");
      this._applyPosterFitClass(activeSlotEl, activeImg);
      activeSlotEl.classList.add("visible");
      return;
    }

    this._currentPosterUrl = url;
    const nextSlot = this._activeSlot === 0 ? 1 : 0;
    const nextEl = this.$.slots[nextSlot];
    const prevEl = this.$.slots[this._activeSlot];

    const backdrop = nextEl.querySelector(".poster-backdrop");
    const mainImg = nextEl.querySelector(".poster-img");

    mainImg.alt = altText || "Movie Poster";
    backdrop.src = url;
    mainImg.src = url;

    const reveal = () => {
      if (this._currentPosterUrl !== url) return;
      this._applyPosterFitClass(nextEl, mainImg);
      nextEl.classList.add("visible");
      prevEl.classList.remove("visible");
      this._activeSlot = nextSlot;
    };

    if (mainImg.complete && mainImg.naturalWidth > 0) {
      reveal();
    } else {
      mainImg.addEventListener("load", reveal, { once: true });
    }
  }

  _applyPosterFitClass(slotEl, imgEl) {
    slotEl.classList.remove("is-landscape", "is-contain");
    const fit = this._config.poster_fit || "auto";
    if (fit === "contain") {
      slotEl.classList.add("is-contain");
      return;
    }
    if (fit === "cover") {
      return;
    }
    // Auto mode: portrait posters fill edge-to-edge; landscape/square artwork gets ambient frame
    if (imgEl.naturalWidth > 0 && imgEl.naturalHeight > 0) {
      const ratio = imgEl.naturalWidth / imgEl.naturalHeight;
      if (ratio >= 0.92) {
        slotEl.classList.add("is-landscape");
      }
    }
  }

  _updateDynamicTimers() {
    if (!this._rendered) return;
    const snap = this._currentSnapshot;
    const isIdle = !snap || snap.mode === "idle";

    // Clock display
    const clockMode = this._config.show_clock || "standby";
    const showClockNow =
      clockMode === "always" || (clockMode === "standby" && isIdle);
    const clockText = showClockNow ? formatClock(new Date(), Boolean(this._config.clock_24h)) : "";

    this.$.marqueeClock.textContent = clockText;
    this.$.marqueeClock.style.display = showClockNow ? "" : "none";

    const showArtDecoClock = showClockNow && isIdle && !snap?.posterUrl;
    this.$.artdecoClock.textContent = clockText;
    this.$.artdecoClock.classList.toggle("hidden", !showArtDecoClock);

    // Live interpolated playback progress
    const showProgress =
      this._config.show_progress &&
      snap &&
      !isIdle &&
      snap.duration !== null &&
      Number(snap.duration) > 0 &&
      snap.position !== null;

    if (!showProgress) {
      this.$.progressSection.classList.add("hidden");
      return;
    }

    const duration = Number(snap.duration);
    const livePos = computeLivePosition(
      snap.position,
      snap.positionUpdatedAt,
      duration,
      snap.mode === "playing"
    );

    if (livePos === null) {
      this.$.progressSection.classList.add("hidden");
      return;
    }

    const pct = Math.min(100, Math.max(0, (livePos / duration) * 100));
    this.$.progressSection.classList.remove("hidden");
    this.$.progressFill.style.width = `${pct.toFixed(2)}%`;
    this.$.timeElapsed.textContent = formatTimecode(livePos);
    this.$.timeTotal.textContent = formatTimecode(duration);
  }

  _handleStageTap() {
    const snap = this._currentSnapshot;
    if (!snap) return;

    if (snap.mode === "idle") {
      this._nextFallback();
      return;
    }

    const action = this._config.tap_action || "more-info";
    if (action === "none") return;

    if (action === "controls") {
      this._setControlsVisible(!this._controlsVisible, true);
      return;
    }

    // Default: open Home Assistant's native more-info dialog for the active media player
    if (snap.playerEntityId) {
      this.dispatchEvent(
        new CustomEvent("hass-more-info", {
          bubbles: true,
          composed: true,
          detail: { entityId: snap.playerEntityId },
        })
      );
    }
  }

  _setControlsVisible(visible, autoHide = false) {
    this._controlsVisible = visible;
    this.$.controlsBar.classList.toggle("visible", visible);
    if (this._controlsHideTimer) {
      clearTimeout(this._controlsHideTimer);
      this._controlsHideTimer = null;
    }
    if (visible && autoHide && !this._config.show_controls) {
      this._controlsHideTimer = window.setTimeout(() => {
        this._controlsVisible = false;
        this.$.controlsBar.classList.remove("visible");
      }, 4500);
    }
  }

  _selectPlayer(entityId) {
    if (this._currentSnapshot?.source === "direct") {
      this._localPinnedPlayer = entityId;
      this._updateView();
      return;
    }
    if (!this._hass) return;
    const payload = { entity_id: entityId };
    if (this._currentSnapshot?.entryId) {
      payload.entry_id = this._currentSnapshot.entryId;
    }
    this._hass.callService("cinema_poster", "select_player", payload);
  }

  _nextFallback() {
    if (this._currentSnapshot?.source === "direct") {
      const count = (this._parsedFallbacks || BUILTIN_FALLBACK_POSTERS).length;
      if (count > 1) {
        this._localFallbackIndex = (this._localFallbackIndex + 1) % count;
        this._startFallbackTimer();
        this._updateView();
      }
      return;
    }
    if (!this._hass || this._currentSnapshot?.source !== "sensor") return;
    const payload = {};
    if (this._currentSnapshot?.entryId) {
      payload.entry_id = this._currentSnapshot.entryId;
    }
    this._hass.callService("cinema_poster", "next_fallback", payload);
  }

  _callPlayerService(service) {
    const entityId = this._currentSnapshot?.playerEntityId;
    if (!this._hass || !entityId) return;
    this._hass.callService("media_player", service, { entity_id: entityId });
  }
}

/* ============================================================================
 * Visual Lovelace Card Editor (<cinema-poster-card-editor>)
 * ============================================================================ */

const EDITOR_STYLES = `
  :host {
    display: block;
    font-family: var(--paper-font-body1_-_font-family, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif);
    color: var(--primary-text-color, #e5e5e5);
  }

  .editor-grid {
    display: flex;
    flex-direction: column;
    gap: 14px;
    padding: 4px 0;
  }

  .row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }

  .field {
    display: flex;
    flex-direction: column;
    gap: 6px;
  }

  label {
    font-size: 12px;
    font-weight: 600;
    color: var(--secondary-text-color, #a8a8b3);
    letter-spacing: 0.02em;
  }

  select,
  input[type="text"],
  input[type="number"],
  textarea {
    width: 100%;
    box-sizing: border-box;
    padding: 9px 10px;
    border-radius: 8px;
    border: 1px solid var(--divider-color, rgba(255, 255, 255, 0.16));
    background: var(--card-background-color, rgba(255, 255, 255, 0.05));
    color: var(--primary-text-color, #ffffff);
    font-size: 14px;
    font-family: inherit;
  }

  textarea {
    min-height: 76px;
    resize: vertical;
    line-height: 1.4;
  }

  .section-divider {
    border: none;
    border-top: 1px solid var(--divider-color, rgba(255, 255, 255, 0.12));
    margin: 4px 0;
  }

  .section-label {
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.1em;
    text-transform: uppercase;
    color: var(--secondary-text-color, #9ca3af);
  }

  .mode-tabs {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 8px;
  }

  .mode-tab {
    appearance: none;
    border: 1px solid var(--divider-color, rgba(255, 255, 255, 0.16));
    background: var(--card-background-color, rgba(255, 255, 255, 0.04));
    color: var(--secondary-text-color, #b4b6c2);
    padding: 9px 10px;
    border-radius: 8px;
    font-size: 13px;
    font-weight: 600;
    cursor: pointer;
    transition: all 140ms ease;
  }

  .mode-tab.active {
    border-color: var(--primary-color, #e5b869);
    background: rgba(229, 184, 105, 0.16);
    color: var(--primary-text-color, #ffffff);
  }

  .toggles {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 10px 14px;
    padding-top: 4px;
  }

  .toggle {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 13px;
    cursor: pointer;
    color: var(--primary-text-color, #e5e5e5);
  }

  .toggle input {
    width: 16px;
    height: 16px;
    accent-color: var(--primary-color, #e5b869);
  }

  .hint {
    font-size: 12px;
    color: var(--secondary-text-color, #9ca3af);
    margin: -4px 0 0;
  }
`;

class CinemaPosterCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = { ...DEFAULT_CONFIG };
    this._hass = null;
    this._sourceMode = null; // "player" | "sensor"
  }

  setConfig(config) {
    this._config = { ...DEFAULT_CONFIG, ...config };
    const ent = String(this._config.entity || "");
    if (!this._sourceMode) {
      this._sourceMode = ent.startsWith("sensor.") ? "sensor" : "player";
    }
    this._render();
  }

  set hass(hass) {
    const firstLoad = !this._hass;
    this._hass = hass;
    if (firstLoad) {
      this._render();
    }
  }

  _getCandidatePlayers() {
    if (!this._hass || !this._hass.states) return [];
    return Object.keys(this._hass.states)
      .filter((id) => id.startsWith("media_player."))
      .sort()
      .map((id) => ({
        id,
        label: this._hass.states[id]?.attributes?.friendly_name
          ? `${this._hass.states[id].attributes.friendly_name} (${id})`
          : id,
      }));
  }

  _getCandidateSensors() {
    if (!this._hass || !this._hass.states) return [];
    return Object.keys(this._hass.states)
      .filter((id) => {
        if (!id.startsWith("sensor.")) return false;
        const attrs = this._hass.states[id]?.attributes || {};
        return "marquee_text" in attrs || id.includes("cinema_poster");
      })
      .sort()
      .map((id) => ({
        id,
        label: this._hass.states[id]?.attributes?.friendly_name
          ? `${this._hass.states[id].attributes.friendly_name} (${id})`
          : id,
      }));
  }

  _emitChange(key, value) {
    const updated = { ...this._config, [key]: value };
    this._config = updated;
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        bubbles: true,
        composed: true,
        detail: { config: updated },
      })
    );
  }

  _switchSourceMode(mode) {
    this._sourceMode = mode;
    const candidates =
      mode === "sensor" ? this._getCandidateSensors() : this._getCandidatePlayers();
    const currentEntity = String(this._config.entity || "");
    const expectedPrefix = mode === "sensor" ? "sensor." : "media_player.";
    if (!currentEntity.startsWith(expectedPrefix) && candidates.length > 0) {
      this._emitChange("entity", candidates[0].id);
    }
    this._render();
  }

  _render() {
    const currentEntity = String(this._config.entity || "");
    const mode =
      this._sourceMode || (currentEntity.startsWith("sensor.") ? "sensor" : "player");
    const isPlayerMode = mode === "player";

    const candidates = isPlayerMode
      ? this._getCandidatePlayers()
      : this._getCandidateSensors();
    const hasCurrent = candidates.some((c) => c.id === currentEntity);
    const entityOptions =
      currentEntity && !hasCurrent && currentEntity.startsWith(isPlayerMode ? "media_player." : "sensor.")
        ? [{ id: currentEntity, label: currentEntity }, ...candidates]
        : candidates;

    const fallbackText = Array.isArray(this._config.fallback_posters)
      ? this._config.fallback_posters
          .map((item) =>
            typeof item === "string"
              ? item
              : [item.title, item.subtitle, item.image_url, item.tagline]
                  .filter(Boolean)
                  .join(" | ")
          )
          .join("\n")
      : String(this._config.fallback_posters || "");

    this.shadowRoot.innerHTML = `
      <style>${EDITOR_STYLES}</style>
      <div class="editor-grid">
        <div class="field">
          <label>Poster Source</label>
          <div class="mode-tabs">
            <button type="button" class="mode-tab${isPlayerMode ? " active" : ""}" id="modePlayer">
              Single Media Player
            </button>
            <button type="button" class="mode-tab${!isPlayerMode ? " active" : ""}" id="modeSensor">
              Multi-Player Sensor
            </button>
          </div>
          <p class="hint">
            ${
              isPlayerMode
                ? "Bind this card directly to one media player — great for dedicated room displays across your home."
                : "Use a Cinema Poster sensor from Settings → Devices & Services to combine multiple players in priority order."
            }
          </p>
        </div>

        <div class="field">
          <label for="entity">${
            isPlayerMode ? "Media Player Entity" : "Cinema Poster Sensor Entity"
          }</label>
          ${
            entityOptions.length > 0
              ? `<select id="entity">
                  ${
                    !entityOptions.some((o) => o.id === currentEntity)
                      ? `<option value="" selected disabled>Select an entity…</option>`
                      : ""
                  }
                  ${entityOptions
                    .map(
                      (opt) =>
                        `<option value="${escapeHtml(opt.id)}"${
                          opt.id === currentEntity ? " selected" : ""
                        }>${escapeHtml(opt.label)}</option>`
                    )
                    .join("")}
                </select>`
              : `<input id="entity" type="text" value="${escapeHtml(
                  currentEntity
                )}" placeholder="${
                  isPlayerMode
                    ? "media_player.living_room_apple_tv"
                    : "sensor.cinema_poster_now_playing"
                }" />`
          }
        </div>

        <hr class="section-divider" />
        <div class="section-label">Lightbox Appearance</div>

        <div class="row">
          <div class="field">
            <label for="theme">Lightbox Theme</label>
            <select id="theme">
              <option value="classic"${this._config.theme === "classic" ? " selected" : ""}>Classic Gold Lightbox</option>
              <option value="crimson"${this._config.theme === "crimson" ? " selected" : ""}>Vintage Crimson Theater</option>
              <option value="noir"${this._config.theme === "noir" ? " selected" : ""}>Noir Monochrome</option>
              <option value="minimal"${this._config.theme === "minimal" ? " selected" : ""}>Minimal Frameless</option>
            </select>
          </div>
          <div class="field">
            <label for="poster_fit">Poster Framing</label>
            <select id="poster_fit">
              <option value="auto"${this._config.poster_fit === "auto" ? " selected" : ""}>Auto (Smart Portrait/Landscape)</option>
              <option value="cover"${this._config.poster_fit === "cover" ? " selected" : ""}>Full-Bleed Cover</option>
              <option value="contain"${this._config.poster_fit === "contain" ? " selected" : ""}>Contain with Ambient Blur</option>
            </select>
          </div>
        </div>

        <div class="row">
          <div class="field">
            <label for="show_clock">Clock Display</label>
            <select id="show_clock">
              <option value="standby"${this._config.show_clock === "standby" ? " selected" : ""}>Standby / Coming Soon Only</option>
              <option value="always"${this._config.show_clock === "always" ? " selected" : ""}>Always Show</option>
              <option value="never"${this._config.show_clock === "never" ? " selected" : ""}>Hidden</option>
            </select>
          </div>
          <div class="field">
            <label for="glow_intensity">Backlight Glow</label>
            <select id="glow_intensity">
              <option value="none"${this._config.glow_intensity === "none" ? " selected" : ""}>None</option>
              <option value="subtle"${this._config.glow_intensity === "subtle" ? " selected" : ""}>Subtle</option>
              <option value="medium"${this._config.glow_intensity === "medium" ? " selected" : ""}>Medium</option>
              <option value="strong"${this._config.glow_intensity === "strong" ? " selected" : ""}>Strong</option>
            </select>
          </div>
        </div>

        <div class="row">
          <div class="field">
            <label for="tap_action">Tap Action (When Playing)</label>
            <select id="tap_action">
              <option value="more-info"${this._config.tap_action === "more-info" ? " selected" : ""}>Open Media Player Controls (More Info)</option>
              <option value="controls"${this._config.tap_action === "controls" ? " selected" : ""}>Toggle On-Poster Playback Controls</option>
              <option value="none"${this._config.tap_action === "none" ? " selected" : ""}>None (Kiosk Mode)</option>
            </select>
          </div>
          ${
            isPlayerMode
              ? `<div class="field">
                  <label for="tmdb_mode">TMDB Theatrical Posters</label>
                  <select id="tmdb_mode">
                    <option value="auto"${(this._config.tmdb_mode || "auto") === "auto" ? " selected" : ""}>Auto (Integration Setting)</option>
                    <option value="prefer"${this._config.tmdb_mode === "prefer" ? " selected" : ""}>Always Prefer TMDB</option>
                    <option value="fallback"${this._config.tmdb_mode === "fallback" ? " selected" : ""}>TMDB Fallback Only</option>
                    <option value="never"${this._config.tmdb_mode === "never" ? " selected" : ""}>Off (Player Art Only)</option>
                  </select>
                </div>`
              : `<div class="field">
                  <label>TMDB Posters</label>
                  <input type="text" value="Managed by Cinema Poster integration" disabled />
                </div>`
          }
        </div>

        <div class="toggles">
          <label class="toggle">
            <input type="checkbox" id="panel_mode"${this._config.panel_mode ? " checked" : ""} />
            Fullscreen Panel Mode
          </label>
          <label class="toggle">
            <input type="checkbox" id="show_marquee"${this._config.show_marquee ? " checked" : ""} />
            Show Marquee Header
          </label>
          <label class="toggle">
            <input type="checkbox" id="show_progress"${this._config.show_progress ? " checked" : ""} />
            Show Progress Bar
          </label>
          <label class="toggle">
            <input type="checkbox" id="show_badges"${this._config.show_badges ? " checked" : ""} />
            Show Cinema Badges
          </label>
          <label class="toggle">
            <input type="checkbox" id="show_tagline"${this._config.show_tagline !== false ? " checked" : ""} />
            Show Movie Tagline
          </label>
          ${
            isPlayerMode
              ? `<label class="toggle">
                  <input type="checkbox" id="include_paused"${
                    this._config.include_paused !== false ? " checked" : ""
                  } />
                  Keep Paused Poster
                </label>`
              : `<label class="toggle">
                  <input type="checkbox" id="show_player_switcher"${
                    this._config.show_player_switcher ? " checked" : ""
                  } />
                  Multi-Player Switcher
                </label>`
          }
          <label class="toggle">
            <input type="checkbox" id="clock_24h"${this._config.clock_24h ? " checked" : ""} />
            24-Hour Clock
          </label>
        </div>

        ${
          isPlayerMode
            ? `
              <hr class="section-divider" />
              <div class="section-label">Marquee &amp; Standby Posters (Optional)</div>
              <div class="row">
                <div class="field">
                  <label for="marquee_playing">Playing Marquee</label>
                  <input id="marquee_playing" type="text" value="${escapeHtml(
                    this._config.marquee_playing || ""
                  )}" placeholder="NOW SHOWING" />
                </div>
                <div class="field">
                  <label for="marquee_idle">Standby Marquee</label>
                  <input id="marquee_idle" type="text" value="${escapeHtml(
                    this._config.marquee_idle || ""
                  )}" placeholder="COMING SOON" />
                </div>
              </div>
              <div class="row">
                <div class="field">
                  <label for="marquee_paused">Paused Marquee</label>
                  <input id="marquee_paused" type="text" value="${escapeHtml(
                    this._config.marquee_paused || ""
                  )}" placeholder="INTERMISSION" />
                </div>
                <div class="field">
                  <label for="fallback_interval">Standby Rotation (sec)</label>
                  <input id="fallback_interval" type="number" min="5" max="3600" step="5" value="${escapeHtml(
                    this._config.fallback_interval ?? 30
                  )}" />
                </div>
              </div>
              <div class="field">
                <label for="fallback_posters">Coming Soon Movies / Posters (one per line)</label>
                <textarea id="fallback_posters" placeholder="Dune: Part Two&#10;Interstellar (2014) | Friday Night Feature&#10;/local/posters/custom.jpg">${escapeHtml(
                  fallbackText
                )}</textarea>
                <p class="hint">Enter movie or show names (pulled automatically from TMDB) or /local/... image paths. Leave blank for TMDB Upcoming or built-in cinema slides.</p>
              </div>
            `
            : ""
        }
      </div>
    `;

    this.shadowRoot.getElementById("modePlayer")?.addEventListener("click", () => {
      this._switchSourceMode("player");
    });
    this.shadowRoot.getElementById("modeSensor")?.addEventListener("click", () => {
      this._switchSourceMode("sensor");
    });

    const bindValue = (id, transform = (v) => v) => {
      const el = this.shadowRoot.getElementById(id);
      if (!el) return;
      el.addEventListener("change", (ev) => {
        this._emitChange(id, transform(ev.target.value));
      });
    };

    const bindChecked = (id) => {
      const el = this.shadowRoot.getElementById(id);
      if (!el) return;
      el.addEventListener("change", (ev) => {
        this._emitChange(id, Boolean(ev.target.checked));
      });
    };

    [
      "entity",
      "theme",
      "poster_fit",
      "show_clock",
      "glow_intensity",
      "tap_action",
      "tmdb_mode",
      "marquee_playing",
      "marquee_paused",
      "marquee_idle",
      "fallback_posters",
    ].forEach((id) => bindValue(id));

    bindValue("fallback_interval", (v) => Math.max(5, Number(v) || 30));

    [
      "panel_mode",
      "show_marquee",
      "show_progress",
      "show_badges",
      "show_tagline",
      "show_player_switcher",
      "include_paused",
      "clock_24h",
    ].forEach(bindChecked);
  }
}

if (!customElements.get("cinema-poster-card")) {
  customElements.define("cinema-poster-card", CinemaPosterCard);
}

if (!customElements.get("cinema-poster-card-editor")) {
  customElements.define("cinema-poster-card-editor", CinemaPosterCardEditor);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === "cinema-poster-card")) {
  window.customCards.push({
    type: "cinema-poster-card",
    name: "Cinema Poster",
    description:
      "Classic Cinema Lightbox that transforms a Home Assistant dashboard into a live movie poster display.",
    preview: true,
    documentationURL: "https://github.com/SCFireEMS/ha-cinema-poster",
  });
}

console.info(
  `%c CINEMA POSTER %c v${CARD_VERSION} `,
  "color: #09090b; background: #e5b869; font-weight: 700; padding: 2px 6px; border-radius: 3px 0 0 3px;",
  "color: #f7d996; background: #1a1815; font-weight: 600; padding: 2px 6px; border-radius: 0 3px 3px 0;"
);
