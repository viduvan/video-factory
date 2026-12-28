"""Story pipeline: text -> TTS -> audio mix -> background video -> MP4 + SRT + metadata."""
from __future__ import annotations
import json
from pathlib import Path
from ..config import Project
from ..core.cache import Cache
from ..core.tts import TTSService
from ..core import audio as A, subs as S, publish as P
from ..core.video import render as R
from ..core.video.brand import watermark_filter
from ..core.ffmpeg import duration
from ..core.log import get
from . import ingest

log = get("vf.story")


def run(proj: Project, stages: set[str] | None = None) -> dict:
    sc = proj.story
    out = proj.p(proj.out_dir); out.mkdir(parents=True, exist_ok=True)
    cache = Cache(proj.p(proj.cache_dir))
    want = (lambda s: stages is None or s in stages)

    # 1. ingest
    text = ingest.normalize(ingest.read_text(proj.p(sc.source)))
    chapters = ingest.split_chapters(text, sc.chapter_regex)
    lines, marks = ingest.to_lines(chapters, sc.chunk_chars, proj.audio)
    (out / "lines.jsonl").write_text("\n".join(json.dumps({"id": l.id, "role": l.role, "text": l.text},
                                     ensure_ascii=False) for l in lines), encoding="utf-8")
    log.info("ingest: %d chapters, %d lines, %d chars", len(chapters), len(lines), sum(len(l.text) for l in lines))
    if not want("tts"):
        return {"lines": len(lines)}

    # 2. TTS (cached, parallel, QC)
    from ..voice.takes import chosen
    rendered = chosen(proj.root, lines) or TTSService(proj.tts, cache, inbox=proj.p("tts_inbox")).render_all(lines)
    flagged = [{"id": r.line.id, "qc": r.qc, "text": r.line.text[:80]} for r in rendered if r.qc]
    (out / "qc_report.json").write_text(json.dumps(flagged, ensure_ascii=False, indent=2), encoding="utf-8")

    # 3. assemble voice track + cues
    voice = out / "voice.wav"
    cues = A.assemble(rendered, voice)
    total = duration(voice)
    id2start = {c.line_id: c.start for c in cues}
    chap_marks = [(id2start.get(i, 0.0), t) for i, t in marks]

    # 4. music + mix
    bed = A.build_music_bed([str(proj.p(g)) for g in proj.music.pool], total, out / "music_bed.wav",
                            crossfade=proj.music.crossfade) if proj.music.enabled else None
    mixed = A.mix(voice, out / "mix.m4a", bed, proj.music.gain_db, proj.music.duck_db, proj.audio.loudness_lufs)

    # 5. subtitles
    sub_cues = S.no_overlap(S.split_long([c for c in cues if c.kind != "Txt"], proj.subs.max_chars))
    srt = S.write_srt(sub_cues, out / f"{proj.name}.vi.srt")
    if not want("video"):
        return {"audio": str(mixed), "srt": str(srt)}

    # 6. background video (watermark baked into the short loop clips -> no 5h re-encode)
    v = proj.video
    wm = watermark_filter(proj.brand.watermark_text, proj.brand.watermark_opacity, v.height)
    files = R.pool([str(proj.p(g)) for g in sc.visual_pool])
    if sc.visual_mode == "loop" and files:
        clips = [R.normalize(f, v, cache, wm) for f in files]
    elif sc.visual_mode == "kenburns" and files:
        clips = [R.kenburns_clip(f, v, cache, sc.change_every, wm, seed=i) for i, f in enumerate(files)]
    else:
        clips = [R.color_clip(v, cache, 60, wm=wm)]
    bg = R.loop_to_length(clips, total + 2, out / "bg.mp4")

    # 7. mux (+ soft subtitle track) ; optional burn
    final = R.mux(bg, mixed, out / f"{proj.name}.mp4", srt if proj.subs.srt else None)
    if proj.subs.burn:
        ass = S.write_ass(sub_cues, out / f"{proj.name}.vi.ass", proj.subs, v.width, v.height)
        final = R.burn_subs(final, ass, out / f"{proj.name}.burned.mp4", v)

    # 8. metadata
    P.write_metadata(proj.publish, chap_marks, out,
                     "Giọng đọc được tạo bằng AI (text-to-speech).")
    log.info("DONE %s (%.1f min)", final, total / 60)
    return {"video": str(final), "srt": str(srt), "minutes": round(total / 60, 1), "flagged": len(flagged)}
