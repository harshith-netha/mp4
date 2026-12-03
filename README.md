# Best Quality Downloader

Paste a link, pick a quality, download. `frontend/` is plain HTML/CSS/JS. `backend/` is FastAPI + yt-dlp + ffmpeg.

## Deploy
1. **Backend on Render.** New > Blueprint > pick this repo (it reads `render.yaml`).
   Or New > Web Service > Docker, with Dockerfile `./backend/Dockerfile` and context `./backend`.
   Set `ALLOWED_ORIGINS` to your site address(es), comma-separated. Copy the service URL when it is live.
2. **Point the frontend at it.** Edit `frontend/config.js` and put the Render URL in `API_URL`. Commit and push.
3. **Frontend on GitHub Pages (or Vercel).** `.github/workflows/pages.yml` deploys `frontend/` automatically (enable **Settings > Pages > Source: GitHub Actions** once on GitHub).
   For Vercel: Add New > Project > pick this repo. Set Root Directory to `frontend`, Framework Preset to Other. Deploy.
4. Add your frontend origin (e.g. `https://harshith-netha.github.io` or Vercel URL) to `ALLOWED_ORIGINS` on Render.

## Run locally
```
cd backend && pip install -r requirements.txt && uvicorn main:app --port 8000
```
Needs ffmpeg and deno installed. Open `frontend/index.html`; on localhost it uses `http://localhost:8000` automatically.

## If YouTube blocks the server ("confirm you're not a bot")
Cloud IPs are often blocked. Export a `cookies.txt` from a browser logged in to YouTube (use a throwaway account, since
automated use can get an account flagged). On Render add it as a Secret File named `cookies.txt`; the backend picks it up
from `/etc/secrets/cookies.txt`. Cookies expire, so you may need to refresh them.

## Settings (env vars)
`ALLOWED_ORIGINS` (default `*`), `MAX_JOBS` (simultaneous downloads, default 2), `COOKIES_FILE` (default `/etc/secrets/cookies.txt`).

Keep yt-dlp current: redeploy now and then, since sites change often. Only download content you have the right to save.
