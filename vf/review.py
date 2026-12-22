"""`vf review pack`: turn a finished/paused run into evidence Claude Code can read
(contact sheets, per-scene frames, loudness/silence numbers, ASR-vs-script diff, texts, metadata)."""
from __future__ import annotations
import difflib, json, re, shutil, subprocess
from pathlib import Path
from . import config
from .core.ffmpeg import duration, run


def _ebur(video: Path) -> dict:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    tail = p[p.rfind("Summary:"):]
    g = lambda rx: (lambda m: float(m[1]) if m else None)(re.search(rx, tail))
    return {"integrated_lufs": g(r"I:\s+(-?[\d.]+) LUFS"), "lra": g(r"LRA:\s+(-?[\d.]+) LU"), "true_peak_dbfs": g(r"Peak:\s+(-?[\d.]+) dBFS")}


def _silences(video: Path, db=-45, min_d=1.5) -> list[tuple[float, float]]:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-af", f"silencedetect=n={db}dB:d={min_d}",
                        "-f", "null", "-"], capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", p)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", p)]
    return [(round(a, 2), round(b, 2)) for a, b in zip(st, en)]


def _frame(video: Path, t: float, out: Path, w=640):
    run(["-ss", f"{t:.2f}", "-i", video, "-frames:v", 1, "-vf", f"scale={w}:-2", "-q:v", 3, out])


def _sheet(frames: list[Path], out: Path, cols=4, labels: list[str] | None = None):
    """Grid of frames with time labels (drawtext) → one JPEG Claude can Read."""
    if not frames:
        return None
    rows = (len(frames) + cols - 1) // cols
    ins, fc = [], []
    for i, f in enumerate(frames):
        ins += ["-i", f]
        lab = (labels or [""] * len(frames))[i].replace(":", r"\:").replace("'", "")
        fc.append(f"[{i}:v]scale=480:270,drawtext=text='{lab}':x=8:y=8:fontsize=22:fontcolor=white:box=1:boxcolor=black@0.6[f{i}]")
    pad = rows * cols - len(frames)
    for k in range(pad):
        fc.append(f"color=c=black:s=480x270:d=1[p{k}]")
    tiles = "".join(f"[f{i}]" for i in range(len(frames))) + "".join(f"[p{k}]" for k in range(pad))
    layout = "|".join(f"{(i % cols) * 480}_{(i // cols) * 270}" for i in range(rows * cols))
    fc.append(f"{tiles}xstack=inputs={rows * cols}:layout={layout}[o]")
    run(ins + ["-filter_complex", ";".join(fc), "-map", "[o]", "-frames:v", 1, "-q:v", 3, out])
    return out


def _asr(video: Path, ref: str) -> dict:
    try:
        from faster_whisper import WhisperModel  # type: ignore
        m = WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
        segs, _ = m.transcribe(str(video), language="vi")
        segs = [(round(s.start, 1), s.text.strip()) for s in segs]
    except Exception as e:
        return {"skipped": f"{type(e).__name__}: {e}"[:200]}
    hyp = " ".join(t for _, t in segs)
    sim = difflib.SequenceMatcher(None, ref.lower(), hyp.lower()).ratio() if ref else None
    return {"similarity": round(sim, 3) if sim is not None else None, "segments": segs}


def pack(project: Path, every: float | None = None, asr: bool = True) -> Path:
    proj = config.load(project)
    out = proj.p(proj.out_dir)
    rv = out / "review"
    if rv.exists():
        shutil.rmtree(rv)
    (rv / "frames").mkdir(parents=True)
    videos = sorted(p for p in out.glob("*.mp4") if not p.name.startswith(("_", "bg")))
    info: dict = {"project": proj.name, "type": proj.type, "videos": {}, "texts": {}}

    # texts the reviewers need
    for name in ("lines.jsonl", "casting.json", "factsheet.json", "translation_review.txt", "veo_prompts.txt",
                 "illustrations.json", "voice_qc.json", "youtube_description.txt", "youtube_metadata.json",
                 "pending_approval.json", "run_state.json"):
        if (out / name).exists():
            shutil.copy(out / name, rv / name); info["texts"][name] = str(rv / name)
    if proj.type == "docu" and proj.p(proj.docu.scenes).exists():
        shutil.copy(proj.p(proj.docu.scenes), rv / "scenes.json"); info["texts"]["scenes.json"] = str(rv / "scenes.json")
    for name in ("vi", "en"):
        for f in out.glob(f"*.{name}.srt"):
            shutil.copy(f, rv / f.name); info["texts"][f.name] = str(rv / f.name)

    # agent log summary (rejections + reasons)
    log = out / "agent_log.jsonl"
    if log.exists():
        ev = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]
        info["rework"] = [{"task": e["task"], "reasons": e.get("reasons")} for e in ev if e["type"] in ("reject", "give_up")]

    # reference text for ASR
    ref = ""
    if (out / "lines.jsonl").exists():
        ref = " ".join(json.loads(l)["text"] for l in (out / "lines.jsonl").read_text(encoding="utf-8").splitlines() if l.strip())
    elif proj.type == "docu" and (rv / "scenes.json").exists():
        sc = json.loads((rv / "scenes.json").read_text(encoding="utf-8"))
        ref = " ".join(n["text"] for s in sc["scenes"] for n in s.get("narration", []) + s.get("dialog", []))

    tl = json.loads((out / "timeline.json").read_text()) if (out / "timeline.json").exists() else None
    for v in videos:
        d = duration(v)
        if tl and proj.type == "docu":                       # one frame in the middle of each scene + right after each cut
            ts = [round((a + b) / 2, 2) for a, b in tl["spans"]] + [round(a + 0.3, 2) for a, _ in tl["spans"][1:]]
            ts = sorted(set(ts))
        else:
            step = every or max(5.0, d / 24)
            ts = [round(x * step + step / 2, 2) for x in range(int(d // step))]
        fr = []
        for t in ts[:60]:
            f = rv / "frames" / f"{v.stem}_{t:08.2f}.jpg"
            _frame(v, t, f); fr.append(f)
        sheets = []
        for k in range(0, len(fr), 16):
            s = _sheet(fr[k:k + 16], rv / f"sheet_{v.stem}_{k // 16 + 1}.jpg",
                       labels=[f"{int(t // 60)}:{t % 60:04.1f}" for t in ts[k:k + 16]])
            sheets.append(str(s))
        info["videos"][v.name] = {"seconds": round(d, 2), "loudness": _ebur(v), "silences_over_1_5s": _silences(v),
                                  "sheets": sheets, "frames": len(fr)}
    main = next((v for v in videos if v.stem.endswith("_vi") or v.stem == proj.name), videos[0] if videos else None)
    if asr and main is not None:
        info["asr_vs_script"] = _asr(main, ref)
    (rv / "review.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")

    md = [f"# Review pack – {proj.name} ({proj.type})", ""]
    if (out / "pending_approval.json").exists():
        pa = json.loads((out / "pending_approval.json").read_text(encoding="utf-8"))
        md += [f"**Đang chờ duyệt:** task `{pa['task']}` – cần xác nhận: " + "; ".join(pa["check"]), ""]
    for name, v in info["videos"].items():
        L = v["loudness"]
        md += [f"## {name} ({v['seconds']} s)", f"- Loudness: {L['integrated_lufs']} LUFS, true peak {L['true_peak_dbfs']} dBFS, LRA {L['lra']}",
               f"- Khoảng lặng > 1.5 s: {v['silences_over_1_5s'] or 'không'}",
               "- Contact sheets: " + ", ".join(Path(s).name for s in v["sheets"]), ""]
    if "asr_vs_script" in info:
        a = info["asr_vs_script"]
        md += ["## Nghe lại bằng ASR", f"- {a.get('skipped') or 'Độ khớp với kịch bản: ' + str(a.get('similarity'))}", ""]
    if info.get("rework"):
        md += ["## Lịch sử làm lại của agent"] + [f"- `{r['task']}`: {r['reasons']}" for r in info["rework"]] + [""]
    md += ["## File văn bản"] + [f"- {k}" for k in info["texts"]]
    (rv / "REVIEW.md").write_text("\n".join(md), encoding="utf-8")
    return rv
