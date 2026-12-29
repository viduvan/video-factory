"""script.txt + story.json → giọng đọc (chuỗi engine của vf) → hoạt hình nhân vật 2D → MP4 + SRT + metadata."""
from __future__ import annotations
import hashlib, json, multiprocessing as mp, os, re, shutil
from pathlib import Path
import numpy as np
from ..config import Project
from ..core import audio as A, publish as P, subs
from ..core import kho
from ..core.kho import Kho
from ..core.ffmpeg import duration, run
from ..core.log import get
from ..core.textnorm import normalize_vi
from ..core.tts import Line, TTSService
from . import bridge, timing as T

log = get("vf.puppet")
SPEAKER = re.compile(r"\s*([^\W\d_][^\W_ ]*(?: [^\W_ ]+){0,2}):\s+")
MODERN = {"hoodie", "tshirt", "sweater"}


def _script(proj: Project) -> tuple[list[list[str]], list[str]]:
    """Sentences of each paragraph, and the voice role of every sentence.

    "BÀ: ..." is read by tts.cast["bà"] and the prefix is not spoken; other paragraphs belong to the narrator.
    """
    from engine.timing import sentences
    cast = {k.casefold(): k for k in proj.tts.cast}
    paras, roles = [], []
    for row in proj.p(proj.puppet.script).read_text(encoding="utf-8").splitlines():
        role, m = "narrator", SPEAKER.match(row)
        if m and m[1].isupper():                                # "Ghi chú: ..." is ordinary narration
            role = cast.get(m[1].casefold())
            if role is None:
                raise ValueError(f"{proj.puppet.script}: người nói '{m[1]}' chưa có trong tts.cast")
            row = row[m.end():]
        sents = sentences(row)
        if sents:
            paras.append(sents); roles += [role] * len(sents)
    if not paras:
        raise ValueError(f"{proj.puppet.script} không có câu nào để đọc")
    return paras, roles


def _pauses(proj: Project, paras) -> list[float]:
    a = proj.audio
    return [a.pause_sentence if k < len(p) - 1 else a.pause_paragraph for p in paras for k in range(len(p))]


def _workdir(proj: Project, name: str) -> Path:
    d = proj.p(proj.out_dir) / name
    (d / "work").mkdir(parents=True, exist_ok=True)
    shutil.copy(proj.p(proj.puppet.story), d / "story.json")
    return d


def _write_timing(d: Path, data: dict):
    text = json.dumps(data, ensure_ascii=False, indent=1)
    f = d / "timing.json"
    if not f.exists() or f.read_text(encoding="utf-8") != text:
        f.write_text(text, encoding="utf-8")
        (d / "work" / "mouth.json").unlink(missing_ok=True)      # the engine never refreshes its lip-sync cache


def lint(story: dict, tl, sources_ok: bool) -> list[str]:
    """Channel rules a machine can check. Facts and looks still need a person or a reviewer."""
    w = list(tl.warn)
    if not sources_ok:
        w.append("thiếu sources.md: phim lịch sử phải ghi nguồn cho từng dữ kiện")
    for k, look in story.get("cast", {}).items():
        if look.get("outfit") in MODERN:
            w.append(f"nhân vật '{k}' mặc đồ hiện đại ({look['outfit']})")
    kinds = [s["spec"].get("kind", "wide") for s in tl.shots]
    for i, s in enumerate(tl.shots):
        n = s["t1"] - s["t0"]
        if n > 9 and len(s["spec"].get("beats", []) + s["spec"].get("labels", [])) < 2:
            w.append(f"cảnh {i} dài {n:.1f}s mà chưa đủ 2 beat/nhãn – chia nhỏ hoặc thêm nhịp")
        if i > 1 and kinds[i] == kinds[i - 1] == kinds[i - 2]:
            w.append(f"cảnh {i - 2}-{i}: ba cảnh '{kinds[i]}' liền nhau")
    return w


def _draft(proj: Project) -> tuple[Path, dict]:
    """Project folder with estimated timing and a silent voice."""
    paras, _ = _script(proj); sents = [s for p in paras for s in p]
    spans, total = T.estimate(sents, _pauses(proj, paras))
    from engine.timing import norm
    d = _workdir(proj, "_draft")
    _write_timing(d, T.build(sents, spans, total, norm))
    run(["-f", "lavfi", "-i", "anullsrc=r=16000:cl=mono", "-t", f"{total:.2f}", d / "voice.wav"])
    return d, json.loads((d / "story.json").read_text(encoding="utf-8"))


def _built(render, d: Path):
    """Build every shot once so bad cues and unknown names surface before rendering."""
    render._G.clear(); render.setup(str(d)); tl = render._G["tl"]
    from engine.shots import build
    for s in tl.shots:
        build(s, tl, render._G["cast"], render._G["env"])
    return tl


def check(proj: Project) -> dict:
    render = bridge.load(proj.puppet.res)
    d, story = _draft(proj); tl = _built(render, d)
    table = [f"câu {i:3d}  {s['text']}" for i, s in tl.S.items()]
    for s in tl.shots:
        sp = s["spec"]; r = f"{s['sents'][0]}-{s['sents'][-1]}" if s["sents"] else "lặng"
        table.append(f"cảnh {s['k']:3d}  {sp.get('kind', 'wide'):8s} {sp.get('set', ''):8s} {s['t0']:6.1f}-{s['t1']:6.1f}s  câu {r}")
    words = sum(len(s["text"].split()) for s in tl.S.values())
    table.append(f"{len(tl.S)} câu, {words} tiếng, {len(tl.shots)} cảnh, ước {tl.duration / 60:.1f} phút")
    r = {"table": table, "warnings": lint(story, tl, proj.p(proj.puppet.sources).exists()), "seconds": tl.duration}
    (proj.p(proj.out_dir) / "kiem_tra.json").write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    return r


def stills(proj: Project, fracs=(0.5,)) -> list[str]:
    render = bridge.load(proj.puppet.res)
    from . import vn
    vn.set_brand(proj.brand.watermark_text, proj.brand.watermark_opacity)
    d, _ = _draft(proj); render._G.clear()
    for f in (d / "work").glob("sheet_*.jpg"):                  # sheets of an older, longer story
        f.unlink()
    return render.stills(str(d), None, list(fracs))


def _heard(voice: Path, norm) -> list[tuple[str, float]]:
    """(word, time) from Whisper, cached per voice file. Empty when speech recognition is not available."""
    f = voice.parent / "work" / f"words_{hashlib.md5(voice.read_bytes()).hexdigest()[:12]}.json"
    if f.exists():
        return [tuple(x) for x in json.loads(f.read_text(encoding="utf-8"))]
    try:
        from ..core import asr
        segs, _ = asr.load_whisper().transcribe(str(voice), language="vi", word_timestamps=True)
        out = [(norm(w.word), round(w.start, 3)) for s in segs for w in s.words or []]
    except Exception as e:                                      # cues then fall back to length-proportional times
        log.warning("không nhận dạng được giọng (%s) → mốc từ chỉ là ước lượng", e)
        return []
    f.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out


def _render_shots(render, d: Path, cfg, brand):
    """Same as the engine's render_all, but every worker loads the Vietnamese pack."""
    tl = render._G["tl"]; (d / "work" / render.SEGS).mkdir(exist_ok=True)
    idx = sorted(range(len(tl.shots)), key=lambda i: tl.shots[i]["f0"] - tl.shots[i]["f1"])
    jobs = min(cfg.jobs or max(1, (os.cpu_count() or 2) - 2), len(idx))
    with mp.get_context("spawn").Pool(jobs) as pool:
        for n, (i, state, sec) in enumerate(pool.imap_unordered(bridge.render_one, [(str(d), i, cfg.res, brand) for i in idx]), 1):
            log.info("[%d/%d] cảnh %d %s %.0fs", n, len(idx), i, state, sec)
    if not render.concat(str(d)):
        raise RuntimeError("còn cảnh chưa dựng xong")


def _sound(proj: Project, d: Path, out: Path, total: float, cache: Kho) -> Path:
    from engine import audio as E
    import soundfile as sf
    E.build(str(d), proj.puppet.mood); work = d / "work"
    pm = proj.music; synth = pm.generator == "pool" and not pm.pool
    names = ["voice", "sfx"] + (["music"] if pm.enabled and synth else [])
    parts = [sf.read(work / f"stem_{n}.wav", dtype="float32")[0] for n in names]
    bus = work / "bus.wav"; sf.write(bus, np.sum(parts, axis=0) * 0.7, E.SR, subtype="FLOAT")
    bed = None
    if pm.enabled and not synth:
        if pm.generator == "pool":
            files = [str(proj.p(g)) for g in pm.pool]
        else:
            from ..core.gen import music_tracks
            files = [str(f) for f in music_tracks(pm.mood, total, cache, pm.generator, min(pm.track_len, total + 5), pm.mood_extra)]
        bed = A.build_music_bed(files, total, work / "music_bed.wav", crossfade=pm.crossfade)
    return A.mix(bus, out / "mix.m4a", bed, pm.gain_db, pm.duck_db, proj.audio.loudness_lufs)


def run_puppet(proj: Project, stages: set[str] | None = None) -> dict:
    if stages == {"stills"}:
        return {"stills": stills(proj)}
    cfg = proj.puppet; out = proj.p(proj.out_dir); out.mkdir(parents=True, exist_ok=True)
    cache = kho.of(proj.root); render = bridge.load(cfg.res)
    from . import vn
    from engine.timing import norm
    brand = (proj.brand.watermark_text, proj.brand.watermark_opacity); vn.set_brand(*brand)

    paras, roles = _script(proj); sents = [s for p in paras for s in p]
    warn = check(proj)["warnings"]                              # stops on bad story.json before any GPU work
    lines = [Line(f"p{i:03d}", normalize_vi(s), r, p) for i, (s, r, p) in enumerate(zip(sents, roles, _pauses(proj, paras)))]
    rendered = TTSService(proj.tts, cache, inbox=proj.p("tts_inbox")).render_all(lines)
    d = _workdir(proj, "_puppet"); voice = d / "voice.wav"
    cues = A.assemble(rendered, voice, lead_in=0.4, tail=0.6)
    _write_timing(d, T.build(sents, [(c.start, c.end) for c in cues], duration(voice), norm, _heard(voice, norm)))
    tl = _built(render, d); story = render._G["story"]
    warn = sorted(set(warn) | set(lint(story, tl, proj.p(cfg.sources).exists())))

    mixed = _sound(proj, d, out, tl.duration, cache)
    _render_shots(render, d, cfg, brand)
    final = out / f"{proj.name}.mp4"
    run(["-i", d / "work" / "video.mp4", "-i", mixed, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "copy", "-shortest",
         "-movflags", "+faststart", final])

    srt = out / f"{proj.name}.vi.srt"
    spans = [tl.sent_span(i) for i in range(len(sents))]
    subs.write_srt(subs.no_overlap(subs.split_long([A.Cue(a, b + 0.25, s) for (a, b), s in zip(spans, sents)], proj.subs.max_chars)), srt)
    (out / "lines.jsonl").write_text("\n".join(json.dumps({"id": l.id, "text": s}, ensure_ascii=False) for l, s in zip(lines, sents)), encoding="utf-8")
    (out / "timeline.json").write_text(json.dumps({"starts": [s["t0"] for s in tl.shots], "total": tl.duration,
                                                   "spans": [[s["t0"], s["t1"]] for s in tl.shots]}), encoding="utf-8")
    pub = proj.publish.model_copy(); pub.title = pub.title or story.get("title", proj.name)
    marks = [(s["t0"], s["spec"]["text"]) for s in tl.shots if s["silent"] and s["spec"].get("text")]
    P.write_metadata(pub, marks, out, "Hình ảnh hoạt hình, giọng đọc và âm nhạc được tạo bằng AI/phần mềm; hình nhân vật là minh hoạ, không phải chân dung.")
    for w in warn:
        log.warning("%s", w)
    log.info("DONE %s (%.1fs)", final, tl.duration)
    return {"video": str(final), "srt": str(srt), "seconds": round(duration(final), 2), "shots": len(tl.shots), "warnings": warn}
