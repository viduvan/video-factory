"""motion.json → TTS (any engine chain, incl. AI Studio inbox) → keyword-synced HTML animation → MP4 + SRT + metadata."""
from __future__ import annotations
import hashlib, json, subprocess, unicodedata
from pathlib import Path
from ..config import Project
from ..core import kho
from ..core.tts import TTSService, Line
from ..core import audio as A, publish as P
from ..core.ffmpeg import run, duration
from ..core.log import get
from . import STYLES_DIR, world3d
from .schema import MotionScript

log = get("vf.motion")
RUNTIME = Path(__file__).parent / "runtime.html"


def _norm(s: str) -> str:
    return unicodedata.normalize("NFC", s).lower()


def _kw_time(narr: str, kw: str | None, v: float, vd: float, i: int, n: int) -> float:
    if kw:
        p = _norm(narr).find(_norm(kw))
        if p >= 0:
            return round(v + vd * p / max(1, len(narr)), 2)
        log.warning("keyword %r not in narration – evenly spaced", kw)
    return round(v + vd * 0.85 * (i + 0.5) / max(1, n), 2)


def timeline(script: MotionScript, durs: list[float], lead0=1.4, lead=0.5, tail=0.7, tail_last=2.8):
    sc, t = [], 0.0
    n = len(script.scenes)
    for i, (s, d) in enumerate(zip(script.scenes, durs)):
        L = (lead0 if i == 0 else lead) + d + (tail_last if i == n - 1 else tail) + s.hold
        sc.append({"s": round(t, 3), "e": round(t + L, 3), "v": round(t + (lead0 if i == 0 else lead), 3), "vd": round(d, 3)})
        t += L
    return sc


LIST_KEYS = ("items", "steps", "chips", "pins", "facts", "lines", "nodes", "routes")
GEO_DIR = Path(__file__).parent / "geo"
FONTS_DIR = Path(__file__).parent / "fonts"
GEO_SETS = [("indochina10", (98, 4, 122, 26)), ("asia50", (60, -15, 160, 60)), ("world110", (-180, -90, 180, 90))]
SFX_FOR = {"pins": "pin", "routes": "whoosh", "lines": "pen"}


def geo_rings(bounds) -> list:
    """Coastline rings (lon/lat) for a map scene: finest bundled dataset that covers the bounds, cropped to them (+10 %)."""
    w, s, e, n = bounds
    name = next(nm for nm, (W, S, E, N) in GEO_SETS if W <= w and S <= s and E >= e and N >= n)
    rings = json.loads((GEO_DIR / f"{name}.json").read_text())["rings"]
    mx, my = (e - w) * 0.1, (n - s) * 0.1
    out = []
    for r in rings:
        xs = [p[0] for p in r]; ys = [p[1] for p in r]
        if max(xs) < w - mx or min(xs) > e + mx or max(ys) < s - my or min(ys) > n + my:
            continue
        out.append(r)
    return out


def _words(narr: str, v: float, vd: float) -> list:
    out, pos = [], 0
    for w in narr.split():
        p = narr.find(w, pos); pos = p + len(w)
        out.append([w, round(v + vd * p / max(1, len(narr)), 3)])
    return out


def _asset(base: Path | None, ref: str | None) -> str | None:
    if not ref or base is None:
        return ref
    if ref.startswith(("http://", "https://", "data:", "file:")):
        return ref
    f = (base / ref).resolve()
    if not f.exists():
        log.warning("asset %s not found – placeholder used", ref); return None
    return f.as_uri()


def build_data(script: MotionScript, tl, watermark: list[str], base: Path | None = None, when=None) -> dict:
    """when(kw) → second the keyword is really spoken (None if absent); without it the time is estimated from the text."""
    scenes, ev = [], []
    def kt(narr, kw, *a):
        x = when(kw) if when and kw else None
        return _kw_time(narr, kw, *a) if x is None else x
    for i, (s, T) in enumerate(zip(script.scenes, tl)):
        d = json.loads(json.dumps(s.data))
        for key in LIST_KEYS:
            if key in d:
                n = len(d[key])
                for j, it in enumerate(d[key]):
                    it["t"] = kt(s.narration, it.get("kw"), T["v"], T["vd"], j, n)
                    ev.append((it["t"], SFX_FOR.get(key, "tick")))
        for side in ("left", "right"):
            if side in d:
                d[side]["t"] = kt(s.narration, d[side].get("kw"), T["v"], T["vd"], 0 if side == "left" else 1, 2)
                ev.append((d[side]["t"], "tick"))
        if s.type == "dateline" and d.get("seal"):
            d["seal_t"] = kt(s.narration, d.get("seal_kw"), T["v"], T["vd"], 1, 2); ev.append((d["seal_t"], "stamp"))
        if s.type == "archive":
            d["t"] = kt(s.narration, d.get("kw"), T["v"], T["vd"], 0, 4) if d.get("kw") else T["s"] + 0.2
            ev.append((d["t"], "shutter"))
        if s.type == "map":
            d.setdefault("bounds", [95, 5, 125, 25]); d["_geo"] = geo_rings(d["bounds"])
        if s.type == "scene3d":
            ev += world3d.time_shots(d["shots"], T, lambda kw, j, n: kt(s.narration, kw, T["v"], T["vd"], j, n), log.warning)
        if "image" in d:
            d["image"] = _asset(base, d["image"])
        if i:
            ev.append((T["s"] + 0.05, "page"))
        sc = {"type": s.type, "data": d, **T}
        if script.captions:
            sc["words"] = _words(s.narration, T["v"], T["vd"])
        scenes.append(sc)
    out = {"scenes": scenes, "header": script.header, "watermark": watermark, "caps": script.captions, "_sfx": ev}
    names = sorted({s.data["world"] for s in script.scenes if s.type == "scene3d"})
    if names:
        out["world3d"] = world3d.page_data(names)
    return out


def build_html(data: dict, style: str, out: Path) -> Path:
    css = (STYLES_DIR / f"{style}.css").read_text(encoding="utf-8")
    fu = lambda f: (FONTS_DIR / f).resolve().as_uri()
    fonts = (f"@font-face{{font-family:'VF Lora';src:url('{fu('Lora-Variable.ttf')}');font-weight:400 700}}"
             f"@font-face{{font-family:'VF Lora';font-style:italic;src:url('{fu('Lora-Italic-Variable.ttf')}');font-weight:400 700}}"
             f"@font-face{{font-family:'VF Sans';src:url('{fu('SourceSans3-Variable.ttf')}');font-weight:200 900}}")
    data = {k: v for k, v in data.items() if not k.startswith("_")}
    html = RUNTIME.read_text(encoding="utf-8").replace("/*IMPORTMAP*/", json.dumps(world3d.importmap()) if "world3d" in data else "{}").replace("/*FONTS*/", fonts).replace("/*STYLE*/", css).replace("/*DATA*/", json.dumps(data, ensure_ascii=False))
    out.write_text(html, encoding="utf-8")
    return out


GPU_ARGS = ["--enable-gpu", "--ignore-gpu-blocklist", "--use-angle=vulkan", "--enable-features=Vulkan"]
FILE_ARGS = ["--allow-file-access-from-files"]          # motion.html loads the bundled three.js modules from disk
GL_NAME = """() => { const g = document.createElement('canvas').getContext('webgl2'); if (!g) return '';
  const e = g.getExtension('WEBGL_debug_renderer_info'); return g.getParameter(e ? e.UNMASKED_RENDERER_WEBGL : g.RENDERER) }"""


def _launch(pw, use_3d: bool):
    """Bundled Chromium for flat videos. For 3D: installed Chrome on the GPU, else software WebGL (same picture, slow)."""
    if not use_3d:
        return pw.chromium.launch()
    try:
        b = pw.chromium.launch(channel="chrome", args=GPU_ARGS + FILE_ARGS)
        pg = b.new_page(); name = pg.evaluate(GL_NAME); pg.close()
        if name and "SwiftShader" not in name:
            log.info("3D on %s", name); return b
        b.close()
    except Exception as e:                              # Chrome not installed, or no usable GPU driver
        log.info("Chrome GPU unavailable: %s", str(e).splitlines()[0])
    log.warning("3D scenes rendered in software – slow. Install Google Chrome + GPU driver to speed up")
    return pw.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"] + FILE_ARGS)


def still_times(script: MotionScript, data: dict) -> list[float]:
    """One review still per scene, near the end of its narration; 3D scenes get one per shot."""
    out = []
    for s, x in zip(script.scenes, data["scenes"]):
        if s.type == "scene3d":
            out += [round(q["t0"] + 0.75 * (q["t1"] - q["t0"]), 2) for q in x["data"]["shots"]]
        else:
            out.append(round(x["v"] + x["vd"] * 0.9, 2))
    return out


def render_frames(html: Path, out_dir: Path, fps: int = 30, chunk: int = 300, times: list[float] | None = None) -> list[Path]:
    """Step the page clock, JPEG screenshots piped into one H.264 file per chunk (temp name → rename on success).
    With `times`, only writes stills (for review) and returns them."""
    from playwright.sync_api import sync_playwright
    out_dir.mkdir(parents=True, exist_ok=True)
    h = hashlib.sha256(html.read_bytes()).hexdigest()[:12]
    parts = []
    with sync_playwright() as pw:
        b = _launch(pw, '"world3d": ' in html.read_text(encoding="utf-8")); pg = b.new_page(viewport={"width": 1920, "height": 1080})
        pg.goto(html.resolve().as_uri()); pg.evaluate("document.fonts.ready.then(()=>1)"); pg.evaluate("Promise.resolve(window.READY).then(()=>1)"); pg.wait_for_timeout(600)
        if times is not None:
            for t in times:
                pg.evaluate("t=>draw(t)", t)
                p = out_dir / f"still_{t:07.2f}.jpg"; pg.screenshot(path=str(p), type="jpeg", quality=85); parts.append(p)
            b.close(); return parts
        total = pg.evaluate("TOTAL"); N = int(total * fps + 0.999)
        for c in range(0, N, chunk):
            fin = out_dir / f"{h}_{c // chunk:03d}.mp4"; parts.append(fin)
            if fin.exists():
                continue
            tmp = fin.with_name(fin.stem + ".tmp.mp4")
            ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-",
                                   "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-r", str(fps), str(tmp)],
                                  stdin=subprocess.PIPE)
            for f in range(c, min(N, c + chunk)):
                pg.evaluate("t=>draw(t)", f / fps)
                ff.stdin.write(pg.screenshot(type="jpeg", quality=92))
            ff.stdin.close()
            if ff.wait() == 0:
                tmp.rename(fin)
            else:
                raise RuntimeError(f"ffmpeg failed on chunk {c // chunk}")
            log.info("chunk %d/%d", c // chunk + 1, (N + chunk - 1) // chunk)
        b.close()
    return parts


def run_motion(proj: Project, stages: set[str] | None = None) -> dict:
    mc = proj.motion
    out = proj.p(proj.out_dir); out.mkdir(parents=True, exist_ok=True)
    cache = kho.of(proj.root)
    script = MotionScript.model_validate_json(proj.p(mc.script).read_text(encoding="utf-8"))
    style = script.style or mc.style
    lines = [Line(f"m{i:02d}", s.narration, "narrator", 0) for i, s in enumerate(script.scenes)]
    rendered = TTSService(proj.tts, cache, inbox=proj.p("tts_inbox")).render_all(lines)
    tl = timeline(script, [r.duration for r in rendered], mc.lead_first, mc.lead, mc.tail, mc.tail_last)
    total = tl[-1]["e"]
    data = build_data(script, tl, proj.brand.watermark_text if mc.watermark else [], proj.p("."))
    html = build_html(data, style, out / "motion.html")
    (out / "timeline.json").write_text(json.dumps({"starts": [x["s"] for x in tl], "total": total,
                                                   "spans": [[x["s"] + (0.5 if i else 0), x["e"] - 0.4] for i, x in enumerate(tl)]}),
                                       encoding="utf-8")
    if stages == {"stills"}:
        for f in (out / "stills").glob("still_*.jpg"):             # shots of an older script
            f.unlink()
        st = render_frames(html, out / "stills", times=still_times(script, data))
        return {"stills": [str(p) for p in st], "seconds": total}

    # voice track: each narration at its v-time
    ins, fc = [], []
    for i, (r, T) in enumerate(zip(rendered, tl)):
        ins += ["-i", r.wav]; ms = int(T["v"] * 1000); fc.append(f"[{i}:a]adelay={ms}|{ms}[a{i}]")
    fc.append("".join(f"[a{i}]" for i in range(len(tl))) + f"amix=inputs={len(tl)}:normalize=0,apad=whole_dur={total:.3f},atrim=0:{total:.3f}[v]")
    voice = out / "voice.wav"
    run(ins + ["-filter_complex", ";".join(fc), "-map", "[v]", "-ar", 48000, voice])
    if script.sfx:
        from .sfx import build_track
        sfx = build_track(data["_sfx"], total, out / "sfx.wav")
        vs = out / "voice_sfx.wav"
        run(["-i", voice, "-i", sfx, "-filter_complex", "[0:a][1:a]amix=inputs=2:normalize=0:duration=first[a]", "-map", "[a]", "-ar", 48000, vs])
        voice = vs
    bed = None
    pm = proj.music
    if pm.enabled:
        if pm.generator in ("stableaudio", "acestep", "dummy"):
            from ..core.gen import music_tracks
            files = [str(f) for f in music_tracks(pm.mood, total, cache, pm.generator, min(pm.track_len, total + 5), pm.mood_extra)]
        else:
            files = [str(proj.p(g)) for g in pm.pool]
        bed = A.build_music_bed(files, total, out / "music_bed.wav", crossfade=pm.crossfade)
    mixed = A.mix(voice, out / "mix.m4a", bed, pm.gain_db, pm.duck_db, proj.audio.loudness_lufs)

    parts = render_frames(html, out / "parts", fps=mc.fps)
    lst = out / "parts.txt"; lst.write_text("".join(f"file '{p.resolve()}'\n" for p in parts))
    silent = out / "video_noaudio.mp4"
    run(["-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent])
    final = out / f"{proj.name}.mp4"
    run(["-i", silent, "-i", mixed, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "copy", "-shortest", final])

    def ts(x):
        ms = int(round(x * 1000)); return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
    srt = out / f"{proj.name}.vi.srt"
    srt.write_text("".join(f"{i + 1}\n{ts(T['v'])} --> {ts(T['v'] + T['vd'] + 0.3)}\n{s.narration}\n\n"
                           for i, (s, T) in enumerate(zip(script.scenes, tl))), encoding="utf-8")
    (out / "lines.jsonl").write_text("\n".join(json.dumps({"id": l.id, "text": l.text}, ensure_ascii=False) for l in lines), encoding="utf-8")
    pub = proj.publish.model_copy(); pub.title = pub.title or script.title
    P.write_metadata(pub, [(T["s"], (s.data.get("heading") or s.data.get("title") or s.type)) for s, T in zip(script.scenes, tl)], out,
                     "Hình ảnh đồ hoạ và giọng đọc được tạo bằng AI.")
    log.info("DONE %s (%.1fs)", final, total)
    return {"video": str(final), "srt": str(srt), "seconds": round(duration(final), 2), "style": style}
