import os, re, time, uuid, shutil, tempfile, threading
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
import yt_dlp

app = FastAPI()
# ALLOWED_ORIGINS (comma-separated) = your site's address; * allows any site
ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",")]
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["*"], allow_headers=["*"])

TMP = tempfile.mkdtemp(prefix="dl_")
JOBS = {}
SLOTS = threading.BoundedSemaphore(int(os.getenv("MAX_JOBS", "2")))
COOKIES_SRC = os.getenv("COOKIES_FILE", "/etc/secrets/cookies.txt")
COOKIES = None
if os.path.exists(COOKIES_SRC):  # optional: helps when YouTube blocks server IPs
    COOKIES = os.path.join(TMP, "cookies.txt")
    shutil.copy(COOKIES_SRC, COOKIES)
BASE = {"quiet": True, "noplaylist": True, **({"cookiefile": COOKIES} if COOKIES else {})}
ANSI = re.compile(r"\x1b\[[0-9;]*m")


class Req(BaseModel):
    url: str
    mode: str = "video"          # video | audio
    height: int | None = None    # None = best available
    container: str = "mp4"       # mp4 | mkv
    audio_fmt: str = "best"      # best | mp3 | flac | wav


@app.get("/api/info")
def info(url: str):
    try:
        with yt_dlp.YoutubeDL(dict(BASE)) as y:
            i = y.extract_info(url, download=False)
    except Exception as e:
        raise HTTPException(400, ANSI.sub("", str(e))[:300])
    fm = i.get("formats") or []
    sz = lambda f: f.get("filesize") or f.get("filesize_approx") or 0
    aud = [f for f in fm if f.get("vcodec") == "none" and f.get("acodec") != "none"]
    best_a = max(aud, key=lambda f: f.get("abr") or 0, default=None)
    vids = {}
    for f in fm:
        h = f.get("height")
        if not h or f.get("vcodec") in (None, "none"):
            continue
        key = (f.get("fps") or 0, f.get("tbr") or 0)
        if h not in vids or key > vids[h]["key"]:
            extra = sz(best_a) if (best_a and f.get("acodec") in (None, "none")) else 0
            vids[h] = {"key": key, "height": h, "fps": int(f.get("fps") or 0),
                       "codec": (f.get("vcodec") or "").split(".")[0], "size": sz(f) + extra}
    video = sorted(vids.values(), key=lambda v: -v["height"])
    for v in video:
        v.pop("key")
    return {"title": i.get("title"), "thumbnail": i.get("thumbnail"), "duration": i.get("duration"),
            "abr": (best_a or {}).get("abr"), "video": video}


def _run(job, r: Req):
    J, d = JOBS[job], os.path.join(TMP, job)
    os.makedirs(d)
    st, n = {"last": None, "i": 0}, (1 if r.mode == "audio" else 2)

    def hook(h):
        if h["status"] == "downloading":
            if h.get("filename") != st["last"]:
                st["last"], st["i"] = h.get("filename"), st["i"] + 1
            tot = h.get("total_bytes") or h.get("total_bytes_estimate") or 0
            p = h["downloaded_bytes"] / tot if tot else 0
            J["percent"] = round(min(99, (min(st["i"], n) - 1 + p) / n * 100), 1)

    o = {**BASE, "outtmpl": f"{d}/%(title).120B.%(ext)s", "progress_hooks": [hook]}
    if r.mode == "audio":
        o["format"] = "ba/b"
        if r.audio_fmt in ("mp3", "flac", "wav"):
            o["postprocessors"] = [{"key": "FFmpegExtractAudio", "preferredcodec": r.audio_fmt, "preferredquality": "320"}]
    else:
        h = r.height
        o["format"] = f"bv*[height<={h}]+ba/b[height<={h}]" if h else "bv*+ba/b"
        o["merge_output_format"] = r.container
        if r.container == "mp4":
            o["format_sort"] = ["res", "fps", "vcodec:h264", "acodec:aac"]
    try:
        with yt_dlp.YoutubeDL(o) as y:
            y.download([r.url])
        files = [os.path.join(d, f) for f in os.listdir(d)]
        J.update(status="done", percent=100, path=max(files, key=os.path.getsize))
    except Exception as e:
        J.update(status="error", error=ANSI.sub("", str(e))[:300])


def run(job, r: Req):
    with SLOTS:  # limits simultaneous downloads so a small server does not run out of memory
        _run(job, r)


@app.get("/health")
def health():
    return {"ok": True}


@app.post("/api/start")
def start(r: Req):
    job = uuid.uuid4().hex
    JOBS[job] = {"status": "running", "percent": 0, "t": time.time()}
    threading.Thread(target=run, args=(job, r), daemon=True).start()
    return {"job": job}


@app.get("/api/progress/{job}")
def progress(job: str):
    J = JOBS.get(job)
    if not J:
        raise HTTPException(404, "Unknown job.")
    return {k: J.get(k) for k in ("status", "percent", "error")}


@app.get("/api/file/{job}")
def file(job: str):
    J = JOBS.get(job)
    if not J or J["status"] != "done":
        raise HTTPException(404, "File not ready.")
    return FileResponse(J["path"], filename=os.path.basename(J["path"]))


def cleanup():
    while True:
        time.sleep(300)
        for k, J in list(JOBS.items()):
            if time.time() - J["t"] > 1800:
                shutil.rmtree(os.path.join(TMP, k), ignore_errors=True)
                JOBS.pop(k, None)


threading.Thread(target=cleanup, daemon=True).start()
