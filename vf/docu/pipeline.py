"""Docu pipeline: scenes.json + clips -> xfade cut -> narration/dialog TTS -> music -> subs (VI/EN) -> MP4s."""
from __future__ import annotations
import json, subprocess
from pathlib import Path
import numpy as np
from ..config import Project
from ..core import kho
from ..core.tts import TTSService, Line
from ..core import audio as A, subs as S, publish as P
from ..core.audio import Cue
from ..core.ffmpeg import duration, run
from ..core.video import render as R
from ..core.video.brand import watermark_filter
from ..core.log import get
from .schema import Script
from .clips import get_provider, export_prompts

log = get("vf.docu")
SR = 48000


def _read(path: Path) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2).copy()


def _write(a: np.ndarray, path: Path):
    import wave
    pcm = (np.clip(a, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())


def _ramp_mask(n: int, spans: list[tuple[float, float]], low: float, ramp: float = 0.15) -> np.ndarray:
    g = np.ones(n, np.float32)
    r = int(ramp * SR)
    for s, e in spans:
        a, b = max(0, int(s * SR)), min(n, int(e * SR))
        if b <= a:
            continue
        g[a:b] = np.minimum(g[a:b], low)
        if a - r > 0:
            g[a - r:a] = np.minimum(g[a - r:a], np.linspace(1, low, r))
        if b + r < n:
            g[b:b + r] = np.minimum(g[b:b + r], np.linspace(low, 1, r))
    return g


def run_docu(proj: Project, stages: set[str] | None = None) -> dict:
    dc = proj.docu
    out = proj.p(proj.out_dir); out.mkdir(parents=True, exist_ok=True)
    cache = kho.of(proj.root)
    script = Script.model_validate_json(proj.p(dc.scenes).read_text(encoding="utf-8"))
    export_prompts(script, out / "veo_prompts.txt")
    if stages == {"prompts"}:
        return {"prompts": str(out / "veo_prompts.txt")}

    # 1. clips -> normalized (with audio) -> xfade chain
    prov = get_provider(dc.clip_provider)
    clips_dir = proj.p(dc.clips_dir)
    v = proj.video
    items = []
    for i, sc in enumerate(script.scenes):
        src = prov.get(script, sc, clips_dir)
        n = R.normalize(src, v, cache, keep_audio=True)
        if sc.trim:
            k = kho.key("trim", n.name, sc.trim)
            if not cache.has("trim", k, "mp4"):
                with cache.make("trim", k, "mp4", f"{sc.id} {sc.trim[0]}–{sc.trim[1]} s") as t:
                    run(["-ss", sc.trim[0], "-to", sc.trim[1], "-i", n, "-c:v", "libx264", "-crf", v.crf, "-preset", v.preset,
                         "-c:a", "aac", t])
            n = cache.path("trim", k, "mp4")
        tr = (sc.transition or dc.default_transition) if i else "fade:0"
        name, _, d = tr.partition(":")
        td = 0.04 if name == "cut" else float(d or 0.8)
        items.append((n, duration(n), "fade" if name == "cut" else name, td if i else 0))
    base = out / "base.mkv"
    starts, total = R.xfade_chain(items, base, v)
    spans = []   # visible part of each scene (outside transitions)
    for i, st in enumerate(starts):
        a = st + (items[i][3] if i else 0)
        b = (starts[i + 1] if i + 1 < len(starts) else total - 1.2)
        spans.append((a, b))

    # 2. TTS for narration + dubbed dialog
    lines, place = [], []
    for i, sc in enumerate(script.scenes):
        for k, n in enumerate(sc.narration):
            lines.append(Line(f"{sc.id}_n{k}", n.text, "narrator")); place.append((i, n, "Narr"))
        for k, d in enumerate(sc.dialog):
            if d.dub:
                lines.append(Line(f"{sc.id}_d{k}", d.text, d.role)); place.append((i, d, "Dial"))
    rendered = TTSService(proj.tts, cache, inbox=proj.p("tts_inbox")).render_all(lines)

    clip_audio = _read(base)
    N = len(clip_audio)
    voice = np.zeros_like(clip_audio)
    cues: list[Cue] = []
    last_narr_end = -1.0
    for r, (i, item, kind) in zip(rendered, place):
        s = starts[i] + item.at
        if kind == "Narr":
            s = max(s, last_narr_end + 0.3)
        a = _read(r.wav); j = int(s * SR)
        voice[j:j + len(a)] += a[:max(0, N - j)]
        e = s + len(a) / SR
        if kind == "Narr":
            last_narr_end = e
        cues.append(Cue(s, e, item.text, kind, getattr(item, "role", "narrator"), r.line.id))
        cues[-1].en = item.en  # type: ignore[attr-defined]
    # keep original Veo dialog (dub=False) as subtitles only
    for i, sc in enumerate(script.scenes):
        for d in sc.dialog:
            if not d.dub:
                c = Cue(starts[i] + d.at, starts[i] + d.at + max(1.5, len(d.text) / 14), d.text, "Dial", d.role)
                c.en = d.en; cues.append(c)  # type: ignore[attr-defined]
        for o in sc.onscreen:
            s = starts[i] + o.at
            c = Cue(s, s + (o.dur or (spans[i][1] - s)), o.text, "Txt"); c.en = o.en  # type: ignore[attr-defined]
            cues.append(c)

    # 3. clip audio: mute whole scenes with dubbed dialog; duck under narration
    mute = [(starts[i], starts[i] + items[i][1]) for i, sc in enumerate(script.scenes)
            if dc.replace_dialog_audio and any(d.dub for d in sc.dialog)]
    g = _ramp_mask(N, mute, 0.0, 0.4)
    narr = [(c.start - 0.2, c.end + 0.3) for c in cues if c.kind == "Narr"]
    g = np.minimum(g, _ramp_mask(N, narr, 10 ** (dc.duck_clip_db / 20)))
    _write(clip_audio * g[:, None], out / "clip_audio.wav")
    _write(voice, out / "voice.wav")

    # 4. music per mood (falls back to music.pool)
    beds = []
    for i, sc in enumerate(script.scenes):
        pats = dc.music_moods.get(sc.mood) or proj.music.pool
        if pats and proj.music.enabled:
            seg = A.build_music_bed([str(proj.p(p)) for p in pats], items[i][1], out / f"_m{i:02d}.wav", seed=i)
            if seg:
                beds.append((starts[i], seg))
    music = None
    if beds:
        m = np.zeros_like(voice)
        for s, f in beds:
            a = _read(f); j = int(s * SR); L = min(len(a), N - j)
            fade = min(int(1.5 * SR), L // 2)
            w = np.ones(L, np.float32); w[:fade] = np.linspace(0, 1, fade); w[L - fade:] = np.linspace(1, 0, fade)
            m[j:j + L] += a[:L] * w[:, None]
        music = out / "music.wav"; _write(m, music)
    mixed = A.mix(out / "voice.wav", out / "mix.m4a", music, proj.music.gain_db, proj.music.duck_db,
                  proj.audio.loudness_lufs, extra_beds=[out / "clip_audio.wav"])

    # 5. final renders (watermark + burned subs per language)
    wm = watermark_filter(proj.brand.watermark_text, proj.brand.watermark_opacity, v.height)
    results = {}
    nosub = out / f"{proj.name}_nosub.mp4"
    run(["-i", base, "-i", mixed, "-map", "0:v", "-map", "1:a"] + (["-vf", wm] if wm else [])
        + ["-c:v", "libx264", "-crf", v.crf, "-preset", v.preset, "-pix_fmt", "yuv420p", "-c:a", "copy", nosub])
    results["nosub"] = str(nosub)
    for lang in dc.langs:
        lc = []
        for c in cues:
            txt = c.text if lang == "vi" else (getattr(c, "en", None) or c.text)
            lc.append(Cue(c.start, c.end, txt, c.kind, c.role, c.line_id))
        lc = S.no_overlap(S.clamp_to_scenes(lc, spans))
        ass = S.write_ass(lc, out / f"{proj.name}.{lang}.ass", proj.subs, v.width, v.height)
        S.write_srt(lc, out / f"{proj.name}.{lang}.srt")
        o = out / f"{proj.name}_{lang}.mp4"
        R.burn_subs(nosub, ass, o, v)
        results[lang] = str(o)

    P.write_metadata(proj.publish, [(starts[i], sc.id) for i, sc in enumerate(script.scenes)], out,
                     "Hình ảnh và giọng nói được tạo bằng AI.")
    (out / "timeline.json").write_text(json.dumps({"starts": starts, "total": total, "spans": spans}), encoding="utf-8")
    log.info("DONE %s", results)
    return results
