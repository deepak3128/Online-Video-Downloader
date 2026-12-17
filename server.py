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


def parse_link(link: str, origin: str):
    vid = video_id_of(link)
    if origin == "cache" and vid:
        with cache_lock:
            hit = parse_cache.get(vid)
        if hit and time.time() - hit[0] < CACHE_TTL:
            return {"status": 1, "data": hit[1]}
        return {"status": 0, "status_code": "cache_miss", "msg": "cache miss"}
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
            parse_cache[vid] = (time.time(), data)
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
