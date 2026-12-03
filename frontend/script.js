// Backend address comes from config.js. For testing you can open the site with ?api=https://YOUR-BACKEND-URL
// and it is remembered in this browser (undo with localStorage.removeItem("api")).
const DEFAULT_API = ["localhost", "127.0.0.1", ""].includes(location.hostname)
  ? "http://localhost:8000" : (window.APP_CONFIG || {}).API_URL;
let API_URL = DEFAULT_API;
try {
  const q = new URLSearchParams(location.search).get("api");
  if (q) localStorage.setItem("api", q.replace(/\/+$/, ""));
  API_URL = localStorage.getItem("api") || DEFAULT_API;
} catch { /* storage blocked: default is used */ }

const $ = s => document.querySelector(s);
let info = null, mode = "video";

const sleep = ms => new Promise(r => setTimeout(r, ms));
const dur = s => { s = Math.round(s || 0); const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), x = s % 60;
  return (h ? h + ":" + String(m).padStart(2, "0") : m) + ":" + String(x).padStart(2, "0"); };
const size = b => !b ? "" : b > 1073741824 ? (b / 1073741824).toFixed(2) + " GB" : Math.round(b / 1048576) + " MB";
const say = (el, t, err) => { el.textContent = t; el.className = err ? "err" : ""; };

async function api(path, opt) {
  let r;
  try { r = await fetch(API_URL + path, opt); }
  catch { throw new Error("Can’t reach the server. Check that the backend is running and API_URL is correct."); }
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.detail || "Something went wrong.");
  return j;
}

function render() {
  const list = $("#list"); list.innerHTML = "";
  $("#contWrap").hidden = mode !== "video";
  let rows;
  if (mode === "video") {
    const max = Math.max(...info.video.map(v => v.height));
    rows = [{ v: "", t: "Best available", s: info.video.length ? info.video[0].height + "p and up to the source’s limit" : "", w: 100 },
      ...info.video.map(v => ({ v: v.height, t: v.height + "p" + (v.fps > 30 ? " " + v.fps + "fps" : ""), s: v.codec, r: size(v.size), w: v.height / max * 100 }))];
  } else {
    rows = [{ v: "best", t: "Original quality", s: "No re-encoding" + (info.abr ? " · " + Math.round(info.abr) + " kbps" : ""), w: 100 },
      { v: "mp3", t: "MP3 320 kbps", s: "Plays on every device", w: 85 },
      { v: "flac", t: "FLAC", s: "Lossless copy of the source", w: 70 },
      { v: "wav", t: "WAV", s: "Uncompressed", w: 55 }];
  }
  rows.forEach((o, i) => {
    const l = document.createElement("label"); l.className = "q";
    l.innerHTML = `<i class="fill" style="width:${o.w}%"></i><input type="radio" name="q" value="${o.v}" ${i ? "" : "checked"}>
      <span><b></b><small></small></span><span class="r"></span>`;
    l.querySelector("b").textContent = o.t;
    l.querySelector("small").textContent = o.s || "";
    l.querySelector(".r").textContent = o.r || "";
    list.append(l);
  });
}

$("#f").addEventListener("submit", async e => {
  e.preventDefault();
  const msg = $("#msg"), go = $("#go");
  go.disabled = true; say(msg, "Looking up formats…"); $("#result").hidden = true;
  try {
    info = await api("/api/info?url=" + encodeURIComponent($("#url").value.trim()));
    $("#thumb").src = info.thumbnail || ""; $("#title").textContent = info.title;
    $("#dur").textContent = info.duration ? dur(info.duration) : "";
    mode = info.video.length ? "video" : "audio";
    document.querySelectorAll(".tabs button").forEach(b => { b.classList.toggle("on", b.dataset.mode === mode); });
    render(); say(msg, ""); say($("#status"), ""); $("#bar").hidden = true; $("#result").hidden = false;
  } catch (err) { say(msg, err.message, true); }
  go.disabled = false;
});

document.querySelectorAll(".tabs button").forEach(b => b.addEventListener("click", () => {
  mode = b.dataset.mode;
  document.querySelectorAll(".tabs button").forEach(x => x.classList.toggle("on", x === b));
  render();
}));

$("#dl").addEventListener("click", async () => {
  const btn = $("#dl"), st = $("#status"), bar = $("#bar");
  const v = document.querySelector("input[name=q]:checked").value;
  const body = { url: $("#url").value.trim(), mode, container: $("#cont").value };
  if (mode === "video") body.height = v ? +v : null; else body.audio_fmt = v;
  btn.disabled = true; bar.hidden = false; bar.firstChild.style.width = "0"; say(st, "Starting…");
  try {
    const { job } = await api("/api/start", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    for (;;) {
      const p = await api("/api/progress/" + job);
      bar.firstChild.style.width = p.percent + "%";
      if (p.status === "error") throw new Error(p.error);
      if (p.status === "done") { say(st, "Done. Your download is starting."); location.href = API_URL + "/api/file/" + job; break; }
      say(st, p.percent < 99 ? "Downloading " + Math.round(p.percent) + "%" : "Merging and finishing…");
      await sleep(700);
    }
  } catch (err) { say(st, err.message, true); }
  btn.disabled = false;
});
