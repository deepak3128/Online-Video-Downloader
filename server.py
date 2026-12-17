#!/usr/bin/env python3
"""
VidsSave clone backend.

Reimplements the user-visible behaviour of the VidsSave YouTube downloader
page (reverse-engineered with REA) on top of yt-dlp:

  POST /api/parse/link        {link, origin}      -> title/thumbnail/duration/resources
  POST /api/download/create   {request: token}    -> {task_id} (background download+merge)
  GET  /api/download/progress?task_id=            -> running/success/failed + progress
  POST /api/download/cancel   {task_id}
  GET  /api/download/file/<task_id>               -> the finished file (attachment)
  POST /api/search            {keyword}           -> keyword search results (hot list)
  GET  /api/server_country                        -> {data: "US"} (shape of the original)

The original site talks to a proprietary encrypted SDK endpoint
(api.vidssave.com/api/downloader-api/parse/link with an encrypted `request`
blob, gated by a Cloudflare Turnstile captcha_required retry). This clone
deliberately does NOT reuse that private API/SDK; it implements the same
frontend flow against its own yt-dlp backend.
"""
import base64
import hashlib
import hmac
import json
import mimetypes
import os
import re
import threading
import time
import urllib.parse
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FRONTEND = ROOT / "frontend"
DATA_DIR = ROOT / "data"
TASK_DIR = Path(os.environ.get("VIDS_SAVE_TASK_DIR", "/tmp/vidssave-clone-tasks"))
UPLOAD_DIR = Path(os.environ.get("VIDS_SAVE_UPLOAD_DIR", "/tmp/vidssave-clone-uploads"))
for d in (DATA_DIR, TASK_DIR, UPLOAD_DIR):
    d.mkdir(parents=True, exist_ok=True)

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8765"))
DAILY_LIMIT = int(os.environ.get("VIDS_SAVE_DAILY_LIMIT", "10"))  # 0 = unlimited
CACHE_TTL = int(os.environ.get("VIDS_SAVE_CACHE_TTL", "3600"))
TOKEN_SECRET = (os.environ.get("VIDS_SAVE_TOKEN_SECRET") or "vidssave-clone-dev-secret").encode()

try:
    import yt_dlp
except ImportError:  # pragma: no cover
    yt_dlp = None

try:
    import imageio_ffmpeg

    FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG_EXE = None


# --------------------------------------------------------------------------- #
# token helpers (opaque resource_content / download requests)
# --------------------------------------------------------------------------- #
def make_token(payload: dict) -> str:
    raw = json.dumps(payload, separators=(",", ":")).encode()
    sig = hmac.new(TOKEN_SECRET, raw, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=") + "." + base64.urlsafe_b64encode(sig).decode().rstrip("=")[:16]


def read_token(token: str):
    try:
        body, _sig = token.split(".", 1)
        raw = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
        return json.loads(raw)
    except Exception:
        return None


# --------------------------------------------------------------------------- #
# in-memory caches / tasks
# --------------------------------------------------------------------------- #
cache_lock = threading.Lock()
parse_cache = {}  # video_id -> (ts, data)
file_cache = {}  # download key -> Path of finished file (repeat downloads are instant)
tasks = {}  # task_id -> dict(status, progress, path, filename, cancelled, info)
tasks_lock = threading.Lock()
limit_lock = threading.Lock()
daily_counts = {}  # ip -> [date_str, count]


def check_daily_limit(ip: str) -> bool:
    """True if allowed. Mirrors the original's 10-files-per-day create limit."""
    if DAILY_LIMIT <= 0:
        return True
    today = time.strftime("%Y-%m-%d")
    with limit_lock:
        cur = daily_counts.get(ip)
        if not cur or cur[0] != today:
            daily_counts[ip] = [today, 0]
            cur = daily_counts[ip]
        if cur[1] >= DAILY_LIMIT:
            return False
        cur[1] += 1
        return True


# --------------------------------------------------------------------------- #
# yt-dlp parsing
# --------------------------------------------------------------------------- #
def human_size(n):
    return n or 0


def _fmt_size(f):
    return f.get("filesize") or f.get("filesize_approx") or 0


def _is_storyboard(f):
    return f.get("format_note") == "storyboard" or (f.get("ext") == "mhtml") or f.get("protocol") == "mhtml"


def resources_from_info(info: dict, page_url: str):
    formats = [f for f in (info.get("formats") or []) if not _is_storyboard(f) and f.get("url")]
    video_groups = {}  # (height, has_audio) -> best format
    audio_by_abr = {}  # rounded abr -> best audio-only format

    def better_video(cur, new):
        # prefer avc-in-mp4 (merge-friendly), then vp9, then av01; then known/larger size
        def score(f):
            vc = (f.get("vcodec") or "").lower()
            rank = 3 if vc.startswith("avc1") else 2 if vc.startswith(("vp9", "vp09")) else 1 if vc.startswith("av01") else 0
            return (rank, 1 if f.get("ext") == "mp4" else 0, 1 if _fmt_size(f) else 0, _fmt_size(f))
        return new if score(new) > score(cur) else cur

    audios = []
    for f in formats:
        vcodec = (f.get("vcodec") or "none") != "none"
        acodec = (f.get("acodec") or "none") != "none"
        height = f.get("height")
        if vcodec and height:
            key = (height, acodec)
            if key not in video_groups or better_video(video_groups[key], f) is f:
                video_groups[key] = f
        elif acodec and not vcodec:
            audios.append(f)

    # audio: bucket abr to the nearest standard rate (48/64/128/256...),
    # prefer m4a/mp4 then webm/opus within a bucket
    STANDARD_ABRS = [32, 48, 64, 96, 128, 160, 192, 256, 320]
    for f in audios:
        raw = float(f.get("abr") or f.get("tbr") or 0)
        if raw <= 0:
            continue
        nearest = min(STANDARD_ABRS, key=lambda s: abs(s - raw))
        abr = nearest if abs(nearest - raw) <= 10 else int(round(raw))
        cur = audio_by_abr.get(abr)
        def ascore(x):
            return (1 if x.get("ext") in ("m4a", "mp4") else 0, _fmt_size(x))
        if cur is None or ascore(f) > ascore(cur):
            audio_by_abr[abr] = f

    video_resources = []
    # no-audio first (ascending), then has-audio (ascending) -- mirrors original sort
    for has_audio in (False, True):
        heights = sorted(h for (h, a) in video_groups if a == has_audio)
        for h in heights:
            f = video_groups[(h, has_audio)]
            ext = (f.get("ext") or "mp4").lower()
            if ext not in ("mp4", "webm", "mov", "mkv", "m4v"):
                ext = "mp4"
            res = {
                "type": "video",
                "quality": f"{h}P",
                "format": ext.upper(),
                "size": _fmt_size(f),
                "has_audio": has_audio,
                "isFast": 0,
            }
            if has_audio:
                # progressive -> direct link, like the original's direct/fast resources
                res.update(download_url=f["url"], download_mode="direct", isFast=1)
            else:
                # adaptive -> server-side merge via download/create task
                best_audio = None
                if audios:
                    best_audio = max(audios, key=lambda x: (1 if x.get("ext") in ("m4a", "mp4") else 0, x.get("abr") or 0))
                selector = f["format_id"] + (f"+{best_audio['format_id']}" if best_audio else "")
                token = make_token({
                    "u": page_url, "sel": selector, "kind": "video",
                    "title": info.get("title") or "video", "q": f"{h}P", "ext": "mp4",
                })
                res.update(download_url="", download_mode="create", resource_content=token)
            video_resources.append(res)

    audio_resources = []
    abrs = sorted(audio_by_abr)
    for i, abr in enumerate(abrs):
        f = audio_by_abr[abr]
        # the lowest-bitrate stream is labelled LOW, mirroring the original
        quality = "LOW" if i == 0 and len(abrs) > 1 else f"{abr}KBPS"
        token = make_token({
            "u": page_url, "sel": f["format_id"], "kind": "audio",
            "title": info.get("title") or "audio", "q": quality, "ext": "mp3", "abr": abr,
        })
        est = _fmt_size(f)
        if est and info.get("duration"):
            # estimate mp3 size for display if we have duration + abr
            est = int(info["duration"] * abr * 1000 / 8) if abr else est
        audio_resources.append({
            "type": "audio",
            "quality": quality,
            "format": "MP3",
            "size": est,
            "has_audio": True,
            "isFast": 0,
            "download_url": "",
            "download_mode": "create",
            "resource_content": token,
            "output_format": "mp3",
        })
    return video_resources + audio_resources


def map_error(msg: str):
    m = (msg or "").lower()
    if "authentication is required" in m or "login required" in m or "account authentication" in m:
        return "reddit_auth_required"
    if "private" in m:
        return "private_account"
    if "not found" in m or "unavailable" in m or "removed" in m or "does not exist" in m:
        return "content_not_found"
    if "rate" in m or "429" in m or "too many" in m:
        return "rate_limited"
    if "timed out" in m or "timeout" in m:
        return "timeout"
    if "invalid" in m or "unsupported url" in m or "no video" in m:
        return "invalid_url"
    return "unknown"


VIDEO_ID_RE = re.compile(r"(?:v=|youtu\.be/|shorts/|live/|embed/)([A-Za-z0-9_-]{11})")


def video_id_of(url: str):
    m = VIDEO_ID_RE.search(url or "")
    return m.group(1) if m else None


# --------------------------------------------------------------------------- #
# Reddit (vidssave.com/reddit parity)
#
# Reddit now blocks unauthenticated API access from most IPs (the original
# site currently fails on tested posts too: "get resource failed"). Two
# supported ways for this backend to read public posts:
#   1. Reddit OAuth app credentials (recommended):
#        REDDIT_CLIENT_ID / REDDIT_CLIENT_SECRET   (script app at
#        https://www.reddit.com/prefs/apps)
#   2. A cookies.txt exported from a logged-in browser:
#        REDDIT_COOKIES=/path/to/cookies.txt      (passed to yt-dlp)
# Without either, yt-dlp is still tried (works on some IPs) and failures are
# reported as status_code "reddit_auth_required".
# --------------------------------------------------------------------------- #
REDDIT_HOST_RE = re.compile(r"^(?:https?://)?(?:[a-z0-9-]+\.)*reddit(?:media)?\.com/", re.I)
REDDIT_POST_ID_RE = re.compile(r"/comments/([a-z0-9]+)", re.I)
REDDIT_SHORT_RE = re.compile(r"redd\.it/([a-z0-9]+)", re.I)


def is_reddit_url(url: str) -> bool:
    return bool(REDDIT_HOST_RE.match(url or "") or REDDIT_SHORT_RE.search(url or ""))


def reddit_post_id(url: str):
    m = REDDIT_POST_ID_RE.search(url or "") or REDDIT_SHORT_RE.search(url or "")
    return m.group(1) if m else None


def reddit_cache_key(url: str):
    vid = video_id_of(url)
    if vid:
        return "yt:" + vid
    pid = reddit_post_id(url)
    if pid:
        return "reddit:" + pid
    fid = facebook_id_of(url)
    return "fb:" + fid if fid else None


# --------------------------------------------------------------------------- #
# Facebook (vidssave.com/facebook parity)
# Public reels/videos often extract without cookies; login-gated posts need
# FACEBOOK_COOKIES=/path/cookies.txt (or YTDLP_COOKIES), or
# FACEBOOK_COOKIES_FROM_BROWSER=firefox|chromium.
# --------------------------------------------------------------------------- #
FB_HOST_RE = re.compile(r"^(?:https?://)?(?:[\w-]+\.)*(facebook|fb\.watch)\.com/", re.I)
FB_ID_RE = re.compile(r"(?:v=|reel/|/videos/|story_fbid=|fb\.watch/|/watch\?v=)([A-Za-z0-9_-]+)")


def is_facebook_url(url: str) -> bool:
    u = url or ""
    return bool(re.match(r"^(?:https?://)?(?:[\w-]+\.)*facebook\.com/", u, re.I)
                or re.match(r"^(?:https?://)?fb\.watch/", u, re.I))


def facebook_id_of(url: str):
    m = FB_ID_RE.search(url or "")
    return m.group(1) if m else None


def _cookie_opts(prefix: str):
    """yt-dlp cookie options from env: <PREFIX>_COOKIES / YTDLP_COOKIES file,
    or <PREFIX>_COOKIES_FROM_BROWSER / YTDLP_COOKIES_FROM_BROWSER."""
    out = {}
    cookie_file = os.environ.get(f"{prefix}_COOKIES") or os.environ.get("YTDLP_COOKIES")
    if cookie_file:
        out["cookiefile"] = cookie_file
    else:
        from_browser = os.environ.get(f"{prefix}_COOKIES_FROM_BROWSER") or os.environ.get("YTDLP_COOKIES_FROM_BROWSER")
        if from_browser:
            out["cookiesfrombrowser"] = (from_browser,)
    return out


def _probe_height(url: str):
    """Probe a direct media URL's height with ffmpeg (FB 'sd' formats carry
    no width/height metadata; the original site labels them e.g. 240p)."""
    if not FFMPEG_EXE:
        return None
    import subprocess
    try:
        r = subprocess.run([FFMPEG_EXE, "-i", url], capture_output=True, text=True, timeout=25)
        m = re.search(r"Video:.*?(\d{3,4})x(\d{3,4})", r.stderr or "")
        return int(m.group(2)) if m else None
    except Exception:
        return None


def parse_facebook(link: str, origin: str):
    if yt_dlp is None:
        return {"status": 0, "status_code": "unknown", "msg": "yt-dlp is not installed"}
    opts = {"quiet": True, "no_warnings": True, "skip_download": True,
            "socket_timeout": 20, "retries": 2}
    opts.update(_cookie_opts("FACEBOOK"))
    if FFMPEG_EXE:
        opts["ffmpeg_location"] = FFMPEG_EXE
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(link, download=False)
    except Exception as e:
        msg = str(e)
        low = msg.lower()
        if "cookies" in low or "logged-in" in low or "login" in low:
            code = "facebook_auth_required"
        elif "no video found" in low:
            code = "content_not_found"
        else:
            code = map_error(msg)
        return {"status": 0, "status_code": code, "msg": msg[:300]}
    if info is None:
        return {"status": 0, "status_code": "content_not_found", "msg": "content not found"}
    if info.get("is_live") or info.get("live_status") == "is_live":
        return {"status": 0, "status_code": "live", "msg": "live video"}
    page_url = info.get("webpage_url") or link
    resources = resources_from_info(info, page_url)
    # Facebook often returns a single metadata-less "sd" mp4 (progressive).
    seen_urls = {r.get("download_url") for r in resources if r.get("download_url")}
    for f in info.get("formats") or []:
        url = f.get("url")
        if not url or url in seen_urls:
            continue
        ext = (f.get("ext") or "").lower()
        if ext not in ("mp4", "webm", "mov", "m4v"):
            continue
        unknown_codec = f.get("vcodec") is None and f.get("acodec") is None
        progressive = unknown_codec or (f.get("vcodec") not in (None, "none") and f.get("acodec") not in (None, "none"))
        if not progressive:
            continue
        h = f.get("height") or _probe_height(url)
        resources.append({"type": "video", "quality": f"{h}P" if h else "SD",
                          "format": ext.upper(), "size": _fmt_size(f), "has_audio": True,
                          "isFast": 0, "download_url": url, "download_mode": "direct"})
        seen_urls.add(url)
    return {"status": 1, "data": {"title": info.get("title") or "", "thumbnail": info.get("thumbnail") or "",
            "duration": info.get("duration") or 0, "is_live": False, "check_score": 0,
            "link": link, "resources": resources}}


_reddit_token = {"value": None, "expires": 0}


def _reddit_oauth_post(url: str):
    """Fetch a post via Reddit OAuth2 (client_credentials). Returns post dict."""
    import urllib.request
    import xml.etree.ElementTree as ET  # noqa: F401  (kept for mpd parsing below)

    cid = os.environ.get("REDDIT_CLIENT_ID", "")
    secret = os.environ.get("REDDIT_CLIENT_SECRET", "")
    ua = os.environ.get("REDDIT_USER_AGENT", "vidssave-clone/1.0 (by /u/deepakatiyar)")
    if not (cid and secret):
        raise RuntimeError("reddit credentials not configured")
    now = time.time()
    if not _reddit_token["value"] or _reddit_token["expires"] <= now:
        basic = base64.b64encode(f"{cid}:{secret}".encode()).decode()
        req = urllib.request.Request(
            "https://www.reddit.com/api/v1/access_token",
            data=urllib.parse.urlencode({"grant_type": "client_credentials"}).encode(),
            headers={"Authorization": f"Basic {basic}", "User-Agent": ua},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            tok = json.loads(resp.read().decode())
        _reddit_token["value"] = tok["access_token"]
        _reddit_token["expires"] = now + int(tok.get("expires_in", 3600)) - 60
    slug = urllib.parse.urlparse(url if "://" in url else "https://" + url).path.strip("/")
    api_url = f"https://oauth.reddit.com/{slug}.json?raw_json=1"
    req = urllib.request.Request(api_url, headers={
        "Authorization": f"Bearer {_reddit_token['value']}", "User-Agent": ua})
    with urllib.request.urlopen(req, timeout=20) as resp:
        listing = json.loads(resp.read().decode())
    return listing[0]["data"]["children"][0]["data"]


def _parse_mpd(url: str, ua: str):
    """Return (video_heights, has_audio) from a DASH manifest (v.redd.it)."""
    import urllib.request
    import xml.etree.ElementTree as ET
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    with urllib.request.urlopen(req, timeout=20) as resp:
        root = ET.fromstring(resp.read().decode("utf-8", "ignore"))
    ns = "{urn:mpeg:dash:schema:mpd:2011}"
    heights, has_audio = set(), False
    for aset in root.iter(f"{ns}AdaptationSet"):
        mime = aset.get("mimeType") or ""
        reps = aset.findall(f"{ns}Representation")
        if mime.startswith("audio") or (reps and (reps[0].get("codecs") or "").startswith(("mp4a", "opus")) and not reps[0].get("height")):
            if reps:
                has_audio = True
            continue
        for rep in reps:
            h = rep.get("height") or rep.get("maxHeight")
            if h:
                heights.add(int(h))
    return sorted(heights), has_audio


def resources_from_reddit_post(post: dict, page_url: str):
    """Build clone resources for a Reddit post (OAuth path)."""
    ua = os.environ.get("REDDIT_USER_AGENT", "vidssave-clone/1.0 (by /u/deepakatiyar)")
    title = post.get("title") or ""
    resources = []
    media = post.get("media") or {}
    rv = media.get("reddit_video") if isinstance(media, dict) else None
    thumbnail = ""
    duration = 0
    preview = ((post.get("preview") or {}).get("images") or [{}])[0]
    if preview.get("source", {}).get("url"):
        thumbnail = urllib.parse.unquote(preview["source"]["url"].replace("&amp;", "&"))

    if rv:
        duration = int(rv.get("duration") or 0)
        thumbnail = thumbnail or urllib.parse.unquote((rv.get("scrubber_media_url") or "").replace("&amp;", "&"))
        dash_url = rv.get("dash_url")
        heights, has_audio = ([], False)
        if dash_url:
            try:
                heights, has_audio = _parse_mpd(dash_url, ua)
            except Exception:
                heights, has_audio = [], False
        if heights:
            for h in sorted(heights):
                sel = f"bestvideo[height<={h}]+bestaudio/best[height<={h}]"
                token = make_token({"u": dash_url, "sel": sel, "kind": "video",
                                    "title": title, "q": f"{h}P", "ext": "mp4"})
                resources.append({"type": "video", "quality": f"{h}P", "format": "MP4",
                                  "size": 0, "has_audio": True, "isFast": 0,
                                  "download_url": "", "download_mode": "create",
                                  "resource_content": token})
            if has_audio:
                token = make_token({"u": dash_url, "sel": "bestaudio/bestaudio[abr<=128]/best",
                                    "kind": "audio", "title": title, "q": "128KBPS",
                                    "ext": "mp3", "abr": 128})
                resources.append({"type": "audio", "quality": "128KBPS", "format": "MP3",
                                  "size": 0, "has_audio": True, "isFast": 0,
                                  "download_url": "", "download_mode": "create",
                                  "resource_content": token, "output_format": "mp3"})
        elif rv.get("fallback_url"):
            token = make_token({"u": rv["fallback_url"], "sel": "best", "kind": "video",
                                "title": title, "q": f"{rv.get('height', '')}P" if rv.get("height") else "ORIGINAL",
                                "ext": "mp4"})
            resources.append({"type": "video", "quality": (f"{rv.get('height', '')}P" if rv.get("height") else "ORIGINAL"),
                              "format": "MP4", "size": 0, "has_audio": True, "isFast": 1,
                              "download_url": "", "download_mode": "create", "resource_content": token})
    elif post.get("is_gallery") and post.get("media_metadata"):
        meta = post["media_metadata"]
        items = ((post.get("gallery_data") or {}).get("items") or [])
        for it in items:
            m = meta.get(it.get("media_id")) or {}
            s = m.get("s") or {}
            is_gif = m.get("e") == "AnimatedImage" and bool(s.get("g"))
            url = (s.get("g") if is_gif else s.get("u")) or ""
            if not url:
                continue
            url = urllib.parse.unquote(url.replace("&amp;", "&"))
            fmt = "GIF" if is_gif else ((s.get("u", "").split("?")[0].rsplit(".", 1)[-1].upper() or "JPG")[:4])
            resources.append({"type": "picture", "quality": f"{s.get('x', '')}×{s.get('y', '')}" if s.get("x") else "ORIGINAL",
                              "format": fmt, "size": 0, "has_audio": False, "isFast": 1,
                              "download_url": url, "download_mode": "direct"})
        if resources and not thumbnail:
            thumbnail = resources[0]["download_url"]
    elif preview.get("source", {}).get("url"):
        src = preview["source"]
        url = urllib.parse.unquote(src["url"].replace("&amp;", "&"))
        ext = (url.rsplit(".", 1)[-1].split("?")[0].upper()[:4]) or "JPG"
        resources.append({"type": "picture", "quality": f"{src.get('width', '')}×{src.get('height', '')}",
                          "format": ext, "size": 0, "has_audio": False, "isFast": 1,
                          "download_url": url, "download_mode": "direct"})
    return title, thumbnail, duration, resources


def parse_reddit(link: str, origin: str):
    """Reddit parse: OAuth API if configured, else yt-dlp (optional cookies)."""
    # 1) OAuth path
    if os.environ.get("REDDIT_CLIENT_ID") and os.environ.get("REDDIT_CLIENT_SECRET"):
        try:
            post = _reddit_oauth_post(link)
        except Exception as e:
            msg = str(e)
            code = "reddit_auth_required" if "401" in msg or "403" in msg else map_error(msg)
            return {"status": 0, "status_code": code, "msg": msg[:300]}
        if post.get("over_18") and not os.environ.get("REDDIT_COOKIES"):
            pass  # oauth app tokens can read NSFW if the app is approved; proceed
        title, thumbnail, duration, resources = resources_from_reddit_post(post, link)
        if not resources:
            # external-link post (youtube/vimeo/...): fall through to yt-dlp on the target
            ext_url = post.get("url") or ""
            if ext_url and not is_reddit_url(ext_url):
                link = ext_url
            else:
                return {"status": 0, "status_code": "content_not_found", "msg": "no downloadable media in post"}
        else:
            return {"status": 1, "data": {"title": title, "thumbnail": thumbnail,
                    "duration": duration, "is_live": False, "check_score": 0,
                    "link": link, "resources": resources}}
    # 2) yt-dlp path (works with cookies, or on IPs Reddit still allows)
    if yt_dlp is None:
        return {"status": 0, "status_code": "unknown", "msg": "yt-dlp is not installed"}
    opts = {"quiet": True, "no_warnings": True, "skip_download": True,
            "socket_timeout": 20, "retries": 2}
    cookie_file = os.environ.get("REDDIT_COOKIES") or os.environ.get("YTDLP_COOKIES")
    if cookie_file:
        opts["cookiefile"] = cookie_file
    from_browser = os.environ.get("REDDIT_COOKIES_FROM_BROWSER")
    if from_browser and not cookie_file:
        opts["cookiesfrombrowser"] = (from_browser,)
    if FFMPEG_EXE:
        opts["ffmpeg_location"] = FFMPEG_EXE
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(link, download=False)
    except Exception as e:
        msg = str(e)
        low = msg.lower()
        code = "reddit_auth_required" if ("authentication" in low or "login required" in low or "403" in low or "blocked" in low) else map_error(msg)
        return {"status": 0, "status_code": code, "msg": msg[:300]}
    if info is None:
        return {"status": 0, "status_code": "content_not_found", "msg": "content not found"}
    # gallery / playlist of images
    if info.get("_type") == "playlist" and info.get("entries"):
        resources = []
        for e in info["entries"]:
            if not e:
                continue
            u = e.get("url") or ""
            ext = (e.get("ext") or "jpg").upper()[:4]
            q = f"{e.get('width', '')}×{e.get('height', '')}" if e.get("width") else "ORIGINAL"
            resources.append({"type": "picture", "quality": q, "format": ext, "size": _fmt_size(e),
                              "has_audio": False, "isFast": 1, "download_url": u, "download_mode": "direct"})
        if resources:
            return {"status": 1, "data": {"title": info.get("title") or "", "thumbnail": info.get("thumbnail") or resources[0]["download_url"],
                    "duration": info.get("duration") or 0, "is_live": False, "check_score": 0,
                    "link": link, "resources": resources}}
    # single image post
    ext = (info.get("ext") or "").lower()
    if ext in ("jpg", "jpeg", "png", "webp", "gif") and info.get("url"):
        q = f"{info.get('width', '')}×{info.get('height', '')}" if info.get("width") else "ORIGINAL"
        return {"status": 1, "data": {"title": info.get("title") or "", "thumbnail": info.get("thumbnail") or info["url"],
                "duration": info.get("duration") or 0, "is_live": False, "check_score": 0, "link": link,
                "resources": [{"type": "picture", "quality": q, "format": ext.upper()[:4], "size": _fmt_size(info),
                               "has_audio": False, "isFast": 1, "download_url": info["url"], "download_mode": "direct"}]}}
    data = {
        "title": info.get("title") or "",
        "thumbnail": info.get("thumbnail") or "",
        "duration": info.get("duration") or 0,
        "is_live": False,
        "check_score": 0,
        "link": link,
        "resources": resources_from_info(info, info.get("webpage_url") or link),
    }
    if not data["resources"] and info.get("url"):
        data["resources"] = [{"type": "video", "quality": "ORIGINAL", "format": ext.upper()[:4] or "MP4",
                              "size": _fmt_size(info), "has_audio": True, "isFast": 1,
                              "download_url": info["url"], "download_mode": "direct"}]
    return {"status": 1, "data": data}


def parse_link(link: str, origin: str):
    cache_key = reddit_cache_key(link)
    if origin == "cache" and cache_key:
        with cache_lock:
            hit = parse_cache.get(cache_key)
        if hit and time.time() - hit[0] < CACHE_TTL:
            return {"status": 1, "data": hit[1]}
        return {"status": 0, "status_code": "cache_miss", "msg": "cache miss"}
    if is_reddit_url(link):
        result = parse_reddit(link, origin)
        if result.get("status") == 1 and cache_key:
            with cache_lock:
                parse_cache[cache_key] = (time.time(), result["data"])
        return result
    if is_facebook_url(link):
        result = parse_facebook(link, origin)
        if result.get("status") == 1 and cache_key:
            with cache_lock:
                parse_cache[cache_key] = (time.time(), result["data"])
        return result
    vid = video_id_of(link)
    if yt_dlp is None:
        return {"status": 0, "status_code": "unknown", "msg": "yt-dlp is not installed"}
    opts = {
        "quiet": True, "no_warnings": True, "skip_download": True,
        "socket_timeout": 20, "retries": 2,
    }
    if FFMPEG_EXE:
        opts["ffmpeg_location"] = FFMPEG_EXE
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(link, download=False)
    except Exception as e:
        return {"status": 0, "status_code": map_error(str(e)), "msg": str(e)[:300]}
    if info is None:
        return {"status": 0, "status_code": "content_not_found", "msg": "content not found"}
    if info.get("is_live") or info.get("live_status") == "is_live":
        return {"status": 0, "status_code": "live", "msg": "live video"}
    data = {
        "title": info.get("title") or "",
        "thumbnail": info.get("thumbnail") or "",
        "duration": info.get("duration") or 0,
        "is_live": False,
        "check_score": 0,
        "link": link,
        "resources": resources_from_info(info, info.get("webpage_url") or link),
    }
    if vid:
        with cache_lock:
            parse_cache["yt:" + vid] = (time.time(), data)
    return {"status": 1, "data": data}


def search_videos(keyword: str, limit: int = 12):
    if yt_dlp is None:
        return []
    opts = {"quiet": True, "no_warnings": True, "skip_download": True, "extract_flat": True,
            "socket_timeout": 20, "default_search": "ytsearch", "noplaylist": True}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"ytsearch{limit}:{keyword}", download=False)
    except Exception:
        return []
    out = []
    for e in (info.get("entries") or []):
        if not e or e.get("live_status") == "is_live":
            continue
        vid = e.get("id")
        out.append({
            "id": vid,
            "title": e.get("title") or "",
            "thumbnail": e.get("thumbnail") or (f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg" if vid else ""),
            "duration": e.get("duration") or 0,
            "url": f"https://www.youtube.com/watch?v={vid}" if vid else "",
        })
    return out


# --------------------------------------------------------------------------- #
# download tasks (download/create + watchProgress equivalent)
# --------------------------------------------------------------------------- #
def sanitize(name: str, fallback="download"):
    name = re.sub(r"[^\w\s.-]+", "", name or "").strip()
    return (name[:120] or fallback)


def run_task(task_id: str, payload: dict):
    with tasks_lock:
        t = tasks[task_id]
    tdir = TASK_DIR / task_id
    tdir.mkdir(parents=True, exist_ok=True)
    title = sanitize(payload.get("title") or "download")
    q = payload.get("q") or ""
    kind = payload.get("kind") or "video"
    if kind == "audio":
        filename = f"{title} ({q}).mp3"
        postprocessors = [{
            "key": "FFmpegExtractAudio", "preferredcodec": "mp3",
            "preferredquality": str(min(int(payload.get("abr") or 128), 320)),
        }]
        fmt = payload.get("sel") or "bestaudio/best"
    else:
        filename = f"{title} ({q}).mp4"
        postprocessors = [{"key": "FFmpegVideoRemuxer", "preferedformat": "mp4"}] if FFMPEG_EXE else []
        fmt = payload.get("sel") or "best"
    # Parallel DASH fragment downloads: YouTube throttles a single
    # connection, so fetching fragments sequentially is very slow.
    # Tune with VIDS_SAVE_CONCURRENT_FRAGMENTS (0 = sequential).
    concurrent = int(os.environ.get("VIDS_SAVE_CONCURRENT_FRAGMENTS", "8"))
    opts = {
        "quiet": True, "no_warnings": True, "socket_timeout": 30, "retries": 3,
        "concurrent_fragment_downloads": concurrent,
        "http_chunk_size": 10485760,
        "outtmpl": str(tdir / "%(title).120B.%(ext)s"),
        "format": fmt,
        "merge_output_format": "mp4",
        "postprocessors": postprocessors,
        "noplaylist": True,
    }
    # Optional aria2c multi-connection downloader if installed and requested
    # (much faster, but progress reporting is coarse while it runs).
    if os.environ.get("VIDS_SAVE_USE_ARIA2C") == "1":
        import shutil as _sh
        if _sh.which("aria2c"):
            opts["external_downloader"] = "aria2c"
            opts["external_downloader_args"] = ["-x16", "-s16", "-j16", "-k1M"]
    if FFMPEG_EXE:
        opts["ffmpeg_location"] = FFMPEG_EXE
    for _prefix in ("FACEBOOK", "REDDIT"):
        _co = _cookie_opts(_prefix)
        if _co:
            opts.update(_co)
            break

    def hook(d):
        if t.get("cancelled"):
            raise yt_dlp.utils.DownloadError("cancelled")
        with tasks_lock:
            if d.get("status") == "downloading":
                total = d.get("total_bytes_estimate") or d.get("total_bytes") or 0
                done = d.get("downloaded_bytes") or 0
                if total:
                    pct = max(1, min(99, int(done * 100 / total)))
                    t["progress"] = max(t.get("progress", 1), pct)

    opts["progress_hooks"] = [hook]

    # Finished-file cache: repeat downloads of the same format skip the
    # YouTube download entirely (like the original's "Fast" cache rows).
    cache_key = hashlib.sha256(json.dumps(
        {k: payload.get(k) for k in ("u", "sel", "kind", "ext", "abr")},
        sort_keys=True).encode()).hexdigest()
    with cache_lock:
        cached = file_cache.get(cache_key)
    if cached and Path(cached).is_file():
        with tasks_lock:
            t.update(status="success", progress=100, path=str(cached), filename=filename)
        return

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(payload["u"], download=True)
        # find produced file (post-processed name may differ)
        files = [p for p in tdir.iterdir() if p.is_file()]
        if not files:
            raise RuntimeError("no output file produced")
        # prefer the requested filename-ish / largest file
        produced = max(files, key=lambda p: p.stat().st_size)
        with cache_lock:
            file_cache[cache_key] = produced
        with tasks_lock:
            t.update(status="success", progress=100, path=str(produced), filename=filename)
    except Exception as e:
        with tasks_lock:
            t.update(status="failed", error=str(e)[:300])


# --------------------------------------------------------------------------- #
# HTTP server
# --------------------------------------------------------------------------- #
STATIC_TYPES = {
    ".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8", ".svg": "image/svg+xml",
    ".png": "image/png", ".ico": "image/x-icon", ".json": "application/json",
}


class Handler(BaseHTTPRequestHandler):
    server_version = "VidsSaveClone/1.0"

    def log_message(self, *a):
        pass

    # -- helpers ----------------------------------------------------------- #
    def send_json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8", "ignore") or "{}")
        except Exception:
            return {}

    def client_ip(self):
        return self.headers.get("X-Forwarded-For", "").split(",")[0].strip() or self.client_address[0]

    def serve_file(self, path: Path):
        if not path.is_file():
            return False
        data = path.read_bytes()
        ctype = STATIC_TYPES.get(path.suffix, "application/octet-stream")
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
        return True

    # -- routing ----------------------------------------------------------- #
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path, qs = parsed.path, urllib.parse.parse_qs(parsed.query)
        if path == "/api/server_country":
            country = (self.headers.get("CF-IPCountry") or "US").upper()[:2]
            return self.send_json({"data": country})
        if path == "/api/download/progress":
            tid = (qs.get("task_id") or [""])[0]
            with tasks_lock:
                t = tasks.get(tid)
                snap = dict(t) if t else None
            if not snap:
                return self.send_json({"status": "failed", "error": "task not found"}, 404)
            if snap["status"] == "success":
                return self.send_json({
                    "status": "success", "task_id": tid, "progress": 100,
                    "download_link": f"/api/download/file/{tid}",
                })
            return self.send_json({
                "status": snap["status"], "task_id": tid,
                "progress": snap.get("progress", 1), "error": snap.get("error", ""),
            })
        if path.startswith("/api/download/file/"):
            tid = path.rsplit("/", 1)[-1]
            with tasks_lock:
                t = tasks.get(tid)
            if not t or t.get("status") != "success" or not t.get("path"):
                return self.send_json({"status": 0, "msg": "file not ready"}, 404)
            fpath = Path(t["path"])
            if not fpath.is_file():
                return self.send_json({"status": 0, "msg": "file gone"}, 404)
            size = fpath.stat().st_size
            self.send_response(200)
            self.send_header("Content-Type", mimetypes.guess_type(str(fpath))[0] or "application/octet-stream")
            fn = urllib.parse.quote(t.get("filename") or fpath.name)
            self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{fn}")
            self.send_header("Content-Length", str(size))
            self.end_headers()
            # stream from disk in chunks (never load a whole video into RAM)
            with open(fpath, "rb") as fh:
                while True:
                    chunk = fh.read(1024 * 1024)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
            return
        # static frontend / SPA fallback
        rel = path.lstrip("/")
        if rel:
            candidate = (FRONTEND / rel).resolve()
            if FRONTEND.resolve() in candidate.parents and candidate.is_file():
                return self.serve_file(candidate)
        return self.serve_file(FRONTEND / "index.html")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path == "/api/parse/link":
            body = self.read_json()
            link = (body.get("link") or "").strip()
            if not link:
                return self.send_json({"status": 0, "status_code": "invalid_url", "msg": "empty link"})
            return self.send_json(parse_link(link, body.get("origin") or "source"))
        if path == "/api/search":
            body = self.read_json()
            kw = (body.get("keyword") or "").strip()
            return self.send_json({"status": 1, "data": {"items": search_videos(kw) if kw else []}})
        if path == "/api/download/create":
            body = self.read_json()
            payload = read_token(body.get("request") or "")
            if not payload or "u" not in payload:
                return self.send_json({"status": 0, "status_code": "invalid_token", "msg": "invalid token"})
            if not check_daily_limit(self.client_ip()):
                return self.send_json({"status": 2, "status_code": "exceed_failed",
                                        "msg": "daily download limit exceeded"})
            tid = uuid.uuid4().hex
            with tasks_lock:
                tasks[tid] = {"status": "running", "progress": 1, "cancelled": False,
                              "path": None, "filename": "", "error": ""}
            threading.Thread(target=run_task, args=(tid, payload), daemon=True).start()
            return self.send_json({"status": 1, "data": {"task_id": tid}})
        if path == "/api/download/cancel":
            body = self.read_json()
            tid = body.get("task_id") or ""
            with tasks_lock:
                if tid in tasks:
                    tasks[tid]["cancelled"] = True
                    tasks[tid]["status"] = "failed"
            return self.send_json({"status": 1})
        if path == "/api/feedback":
            body = self.read_json()
            with open(DATA_DIR / "feedback.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps({"ts": time.time(), **body}, ensure_ascii=False) + "\n")
            return self.send_json({"status": 1, "data": "ok"})
        if path == "/api/upload-img":
            return self.handle_upload()
        return self.send_json({"status": 0, "msg": "not found"}, 404)

    def handle_upload(self):
        ctype = self.headers.get("Content-Type") or ""
        length = int(self.headers.get("Content-Length") or 0)
        if length > 6 * 1024 * 1024:
            return self.send_json({"error": "oversize"}, 413)
        raw = self.rfile.read(length) if length else b""
        m = re.search(r"boundary=(.+)", ctype)
        if not m:
            return self.send_json({"error": "bad multipart"}, 400)
        boundary = m.group(1).strip().strip('"').encode()
        name = "upload" + str(uuid.uuid4().hex[:8])
        for part in raw.split(b"--" + boundary):
            if b"filename=" in part and b"\r\n\r\n" in part:
                head, _, content = part.partition(b"\r\n\r\n")
                content = content.rstrip(b"\r\n")
                fm = re.search(rb'filename="([^"]+)"', head)
                if fm:
                    ext = Path(fm.group(1).decode("utf-8", "ignore")).suffix.lower() or ".png"
                    if ext not in (".png", ".jpg", ".jpeg", ".gif", ".webp"):
                        ext = ".png"
                    dest = UPLOAD_DIR / (name + ext)
                    dest.write_bytes(content)
                    return self.send_json({"status": 1, "data": f"/uploads/{dest.name}"})
        return self.send_json({"error": "no file"}, 400)


def main():
    if yt_dlp is None:
        print("ERROR: yt-dlp is not installed in this Python interpreter.")
        print("You are probably running system Python instead of the project venv.")
        print("Fix:")
        print("  cd /home/deepak/vidssave-clone")
        print("  . .venv/bin/activate")
        print("  pip install -r requirements.txt   # first time only")
        print("  python server.py")
        raise SystemExit(1)
    ThreadingHTTPServer.allow_reuse_address = True
    try:
        server = ThreadingHTTPServer((HOST, PORT), Handler)
    except OSError as e:
        if e.errno == 98:  # address already in use: another instance is running
            print(f"Port {PORT} is already in use — the clone is probably already running.")
            print(f"Open http://{HOST}:{PORT}/youtube-video-downloader-8hs")
            print("To run a second instance on another port:  PORT=8766 python server.py")
            print("To stop the running one:  fuser -k 8765/tcp   (or: pkill -f 'python server.py')")
            raise SystemExit(1) from None
        raise
    print(f"VidsSave clone listening on http://{HOST}:{PORT}  (yt-dlp={'ok' if yt_dlp else 'MISSING'}, ffmpeg={FFMPEG_EXE or 'system'})")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
