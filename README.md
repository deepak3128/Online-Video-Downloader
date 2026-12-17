# VidsSave YouTube Downloader — clone

A working clone of the VidsSave YouTube downloader page
(`https://vidssave.com/youtube-video-downloader-8hs`), reverse-engineered
with REA (`capture_browser_scenario` runtime captures + static analysis of
the exported Next.js chunks and the downloader SDK).

## What was reverse-engineered (REA evidence)

Runtime (Chromium, controlled replay — paste a YouTube link, click Download):

- `GET https://vidssave.com/api/server_country` → `{"data":"IN"}` on load.
- A Cloudflare Turnstile widget (`sitekey 0x4AAAAAAFSD3er0gnYH_CDu`, compact,
  interaction-only) is rendered on page load.
- `POST https://api.vidssave.com/api/downloader-api/parse/link` twice
  (a `origin:"cache"` call, then `origin:"source"`), body
  `auth=4c9b7d21&svs=20014&request=<encrypted blob>`, response
  `{"data":"<encrypted blob>"}` — the real protocol lives in an obfuscated
  external SDK (`window.DownloaderSDKs["4c9b7d21"].create({commParams:{domain:"vidssave.com",siteDomain:"vidssave.com"}})`
  → `parseLink/parseBlogger/parsePosts/createDownload/watchProgress/cancelDownload`).
- On `captcha_required` the site wrapper retries `parse/*` with a Turnstile
  token + device-info JSON (`dinfo`) + `userKey`, persisting
  `localStorage["downloader_captcha_required"]=1`.
- Result for `dQw4w9WgXcQ`: embed iframe, title, `03:33`, Video group
  (MP4 1440P/2160P/144P/1080P/480P…) and Music group (MP3 48/128/256KBPS, LOW),
  every row badged “Fast” (cache/direct), one shared “Show More” toggle.
- An older/alternate plain API builder also exists in the chunks:
  `POST https://api.vidssave.com/api/contentsite_api/<path>` with
  `hostname=vidssave.com&auth=4c9b7d21&domain=api-ak.vidssave.com&…`
  (used e.g. for `media/hot_list`).

Static (REA-exported chunks, incl. the 74 KB panel chunk):

- Panel states: 0 idle · 1 loading (simulated % + “Checking link validity… /
  Fetching available resolutions… / Almost ready!”) · 2 error
  (“get resource failed, …” + retry) · 3 result.
- Paste auto-submits; Enter submits; non-URL text becomes a keyword search
  of the hot/trending list; `youtube.com/@…` channel links are refused;
  live streams are refused; `?type=analysis-now&url=` and `/watch?v=` /
  `/shorts/<id>` auto-parse (the “add vids before the URL” trick).
- Resources: `{type, quality, format/output_format, size, download_url,
  download_mode (direct|create|check_download), isFast, has_audio,
  resource_content}`. Video dedupe/sort: no-audio ascending, then has-audio
  ascending. Each group shows 5 rows, one shared Show More/Less.
- Clicking a direct/fast row downloads the `download_url` directly.
  Clicking a create row opens the “Preparing your video — just a moment”
  popup → `POST download/create {request: resource_content}` → either an
  immediate `download_link`, or `task_id` + SDK progression polling
  (`running` progress % → `success` download_link / `failed`), cancel via
  `download/cancel {task_id}`. `status:2` = daily-limit dialog
  (10 files/day); success shows the pulsing green “Download Now” button.
- Empty submit shows the “⚠️ Please enter the URL ⚠️ e.g. <example>” popover
  (2nd time: dark overlay + pointing hand).
- Design tokens: `--brand-primary:#00c246`, panel gradient
  `#0085cf → #01c5c9`, quality badge `#ffaf32`, Arial.

## What this clone does / does not do

Same user-visible working flow and layout (header/nav, hero panel, input,
loading/error/result states, format rows with Fast badges, Show More,
preparing-download popup with progress polling + cancel/retry, daily-limit
dialog, keyword search, feedback modal, share button, guides/FAQ/footer
sections, language dropdown for core strings in en/es/fr/de/pt/it/id/hi).

Deliberate differences (the original's private backend cannot be reused):

- **Own backend via yt-dlp** instead of VidsSave's encrypted SDK/API key.
  Progressive formats are direct downloads; adaptive video is merged and
  audio is converted to MP3 server-side in a background task
  (`/api/download/create` → poll `/api/download/progress`), mirroring their
  `download/create` + `watchProgress` UX with plain JSON.
- No Cloudflare Turnstile, ads, analytics (GA/Clarity/pushlog), or VidMate
  app upsell dialogs. The in-memory parse cache replaces their server cache
  (first parse of a video is a cache miss, repeat parses hit the cache and
  merge as “Fast”, exactly like the original two-phase flow).
- YouTube, **Reddit** (`/reddit`) and **Facebook** (`/facebook`) are
  functional; other platform nav items render their exact
  titles/placeholders and explain they aren't implemented.
- **Facebook** (REA-verified on vidssave.com/facebook): paste a public
  video/Reel link (`facebook.com/watch`, `/reel/…`, `/<page>/videos/…`,
  `fb.watch/…`). Public reels/videos parse without login (verified);
  login-gated posts need `FACEBOOK_COOKIES=/path/cookies.txt` (or
  `FACEBOOK_COOKIES_FROM_BROWSER=firefox`) and otherwise return a clear
  “not accessible without login” error. FB's metadata-less `sd` format is
  labelled by probing its real height with ffmpeg (e.g. `240P`), matching
  the original's rows.
- **Reddit** (`vidssave.com/reddit` parity, REA-verified 2026-12-17 — note
  the original currently returns “get resource failed” for tested posts):
  paste a public post link (`reddit.com/r/…/comments/…`, `redd.it/…`).
  Video posts offer merged MP4 qualities (video+audio merged, like the
  original) plus MP3; image posts and galleries offer full-resolution
  picture downloads. Reddit now blocks unauthenticated API access from
  most IPs, so configure **one** of:
  - Reddit OAuth app (recommended): create a *script* app at
    https://www.reddit.com/prefs/apps, then set
    `REDDIT_CLIENT_ID=… REDDIT_CLIENT_SECRET=…` (optional
    `REDDIT_USER_AGENT=…`) and restart. Parses via `oauth.reddit.com`.
  - Cookies: export `cookies.txt` from a logged-in browser session and set
    `REDDIT_COOKIES=/path/to/cookies.txt` (passed to yt-dlp).
  Without either, the page shows a clear “Reddit requires authentication”
  error if Reddit blocks the server IP (yt-dlp is still tried first).
- Daily limit: 10 create-tasks/day/IP by default
  (`VIDS_SAVE_DAILY_LIMIT=0` disables), mirroring the original dialog.

## Run

Requires Python 3.10+ and network access to YouTube. ffmpeg is provided
automatically via the `imageio-ffmpeg` wheel (no system ffmpeg needed).

```bash
cd vidssave-clone
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python server.py            # http://127.0.0.1:8765/
```

Open http://127.0.0.1:8765/youtube-video-downloader-8hs , paste a YouTube
link (paste auto-submits), pick a format, and download.

Env vars: `HOST`, `PORT`, `VIDS_SAVE_DAILY_LIMIT`, `VIDS_SAVE_CACHE_TTL`,
`VIDS_SAVE_TASK_DIR`, `VIDS_SAVE_UPLOAD_DIR`, `VIDS_SAVE_TOKEN_SECRET`,
`VIDS_SAVE_CONCURRENT_FRAGMENTS` (default 8; parallel DASH fragment
downloads — YouTube throttles single connections), `VIDS_SAVE_USE_ARIA2C=1`
(use aria2c multi-connection downloader if installed).

Download speed notes: adaptive formats are downloaded **to this server**
(concurrently, in fragments) and then streamed to you, so your speed is
capped by the slower of YouTube→server and server→you. Finished files are
cached in memory, so repeat downloads of the same format are served
instantly from disk, like the original's "Fast" cache rows. For maximum
speed deploy on a host with fast bandwidth close to YouTube's CDN, and/or
install `aria2c` and set `VIDS_SAVE_USE_ARIA2C=1`.

Note: downloading copyrighted content may violate YouTube's Terms of
Service and local law — this is a technical clone for learning/local use.
