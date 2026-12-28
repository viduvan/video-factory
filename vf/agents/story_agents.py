"""Agents for the audio-story line. Each has ONE job and reports metrics the orchestrator can judge."""
from __future__ import annotations
import json, subprocess
from pathlib import Path
from .base import Agent, Context, Task, register
from ..core.tts import TTSService, Line
from ..core import audio as A, subs as S, publish as P, qc
from ..core.textnorm import normalize_vi
from ..core.video import render as R
from ..core.video.brand import watermark_filter
from ..core.ffmpeg import duration
from ..story import ingest


def _lines(ctx) -> list[Line]:
    return ctx.state["lines"]


@register
class IngestAgent(Agent):
    name = "ingest"
    role = "Đọc file truyện, tách chương → đoạn → câu vừa độ dài TTS"

    def run(self, task, ctx):
        sc, proj = ctx.proj.story, ctx.proj
        text = ingest.normalize(ingest.read_text(proj.p(sc.source)))
        chs = ingest.split_chapters(text, sc.chapter_regex)
        lines, marks = ingest.to_lines(chs, sc.chunk_chars, proj.audio)
        ctx.state.update(lines=lines, marks=marks, chapters=[c.title for c in chs])
        p = ctx.out / "lines.jsonl"
        p.write_text("\n".join(json.dumps({"id": l.id, "role": l.role, "text": l.text}, ensure_ascii=False) for l in lines),
                     encoding="utf-8")
        return self.report(task, artifacts={"lines": str(p)},
                           metrics={"chapters": len(chs), "lines": len(lines), "chars": sum(len(l.text) for l in lines),
                                    "max_len": max((len(l.text) for l in lines), default=0)})


@register
class TextPrepAgent(Agent):
    name = "text_prep"
    role = "Chuẩn hoá chữ cho máy đọc: số, ngày tháng, viết tắt, từ điển phát âm riêng"

    def run(self, task, ctx):
        pron = dict(task.inputs.get("pron", {}))
        for fb in task.inputs.get("rework_evidence", {}).get("pron_add", []):
            pron.update(fb)
        changed = 0
        for l in _lines(ctx):
            new = normalize_vi(l.text, pron)
            if new != l.text:
                l.meta["orig"] = l.text; l.text = new; changed += 1
        leftover = [l.id for l in _lines(ctx) if any(ch.isdigit() for ch in l.text)]
        return self.report(task, metrics={"changed": changed, "digits_left": len(leftover)})


@register
class CastingAgent(Agent):
    name = "casting"
    role = "Gán vai (người dẫn/nhân vật) và cảm xúc cho từng câu bằng LLM Qwen3"
    uses_llm = True
    batch = 25

    SYS = ("Bạn là đạo diễn kịch truyền thanh. Với mỗi dòng, xác định ai đang nói (chỉ dùng vai trong danh sách cho phép) "
           "và cảm xúc ngắn gọn (bình thường, vui, buồn, giận, sợ, thì thầm, hào hứng). Lời kể ngoài ngoặc kép là người dẫn. "
           'Trả về JSON {"items":[{"id":"...","role":"...","emotion":"..."}]}.')

    def run(self, task, ctx):
        roles = ["narrator"] + list(ctx.proj.tts.cast.keys())
        lines = [l for l in _lines(ctx) if not l.meta.get("title")]
        if ctx.llm is None or len(roles) == 1:
            return self.report(task, notes="skip: no LLM or no cast", metrics={"assigned": 0, "invalid": 0})
        fb = ("\nYÊU CẦU SỬA TỪ ĐIỀU PHỐI: " + task.feedback[-1]) if task.feedback else ""
        invalid, assigned = [], 0
        for i in range(0, len(lines), self.batch):
            chunk = lines[i:i + self.batch]
            user = (f"Vai cho phép: {roles}{fb}\n\n" + "\n".join(f'{l.id}: {l.text}' for l in chunk))
            res = ctx.llm.chat_json(self.SYS, user)
            by = {it.get("id"): it for it in res.get("items", [])}
            for l in chunk:
                it = by.get(l.id)
                if not it:
                    continue
                if it.get("role") not in roles:
                    invalid.append(l.id); continue
                if l.role == "narrator":           # explicit [Vai] tags from the text always win
                    l.role = it["role"]
                l.meta["emotion"] = it.get("emotion", "")
                assigned += 1
        p = ctx.save_json("casting.json", [{"id": l.id, "role": l.role, "emotion": l.meta.get("emotion"), "text": l.text}
                                          for l in lines])
        return self.report(task, artifacts={"casting": str(p)},
                           metrics={"assigned": assigned, "invalid": len(invalid), "total": len(lines)})


@register
class VoiceAgent(Agent):
    name = "voice"
    role = "Đọc từng câu bằng VieNeu-TTS (giọng Bắc), có cache; khi bị trả về thì đọc lại đúng các câu lỗi"

    def run(self, task, ctx):
        from ..voice.takes import chosen
        mine = chosen(ctx.proj.root, _lines(ctx))
        if mine:
            ctx.state.update(rendered=mine, studio_takes=True)
            return self.report(task, notes="dùng các lượt thu đã chọn trong VF Studio",
                               metrics={"lines": len(mine), "retaken": 0, "seconds": round(sum(r.duration for r in mine), 1)})
        bad = set(task.inputs.get("rework_evidence", {}).get("bad_ids", []))
        for l in _lines(ctx):
            if l.id in bad:   # new take: different seed -> new cache key
                l.meta["take"] = l.meta.get("take", 0) + 1
        from ..core.tts import InboxPending
        svc = TTSService(ctx.proj.tts, ctx.cache, inbox=ctx.proj.p("tts_inbox"))
        try:
            rendered = svc.render_all(_lines(ctx))
        except InboxPending as e:
            return self.report(task, wait=True, artifacts={"requests": e.manifest},
                               notes=f"{len(e.missing)} câu chờ giọng từ AI Studio → tạo file <id>.wav trong tts_inbox/ "
                                     f"(danh sách: {e.manifest}) rồi chạy lại",
                               metrics={"missing": len(e.missing), "missing_ids": e.missing[:50]})
        ctx.state["rendered"] = rendered
        return self.report(task, metrics={"lines": len(rendered), "retaken": len(bad),
                                          "seconds": round(sum(r.duration for r in rendered), 1)})


@register
class VoiceQCAgent(Agent):
    name = "voice_qc"
    role = "Nghe lại: kiểm tra độ dài/ký tự, khoảng lặng, (tuỳ chọn) nhận dạng giọng nói so với văn bản"
    asr_sample = 0.1

    def _asr(self, rendered, sample):
        try:
            import faster_whisper  # type: ignore  # noqa: F401
        except ImportError:
            return {}
        from ..core import gpu
        from ..core.asr import load_whisper, similarity
        import random
        picks = random.Random(0).sample(rendered, max(1, int(len(rendered) * sample)))
        out = {}
        with gpu.slot("whisper"):
            m = load_whisper()
            for r in picks:
                segs, _ = m.transcribe(str(r.wav), language="vi")
                hyp = " ".join(s.text for s in segs)
                out[r.line.id] = similarity(r.line.text, hyp)
        return out

    def run(self, task, ctx):
        rendered = ctx.state["rendered"]
        if ctx.state.get("studio_takes"):                 # đã nghe bằng ASR và được người dùng chọn: không thu đè
            p = ctx.save_json("voice_qc.json", {"bad": {}, "asr": {r.line.id: r.line.meta["diem"] for r in rendered}})
            return self.report(task, artifacts={"voice_qc": str(p)}, notes="giọng đã kiểm trong VF Studio",
                               metrics={"bad": 0, "bad_ratio": 0.0, "asr_checked": len(rendered), "rework_evidence": {"bad_ids": []}})
        bad = {r.line.id: r.qc for r in rendered if r.qc}
        for r in rendered:
            if r.line.id not in bad:
                iss = qc.check_speech(r.wav, r.line.text)
                if iss:
                    bad[r.line.id] = iss
        sim, asr_note = {}, ""
        if task.inputs.get("asr", True):
            try:
                sim = self._asr(rendered, task.inputs.get("asr_sample", self.asr_sample))
            except Exception as e:   # ASR is a bonus check: never block the line because of it
                asr_note = f"ASR bỏ qua: {type(e).__name__}"
        for k, v in sim.items():
            if v < 0.8:
                bad.setdefault(k, []).append(f"asr_similarity={v:.2f}")
        p = ctx.save_json("voice_qc.json", {"bad": bad, "asr": sim})
        n = len(rendered)
        return self.report(task, artifacts={"voice_qc": str(p)}, notes=asr_note,
                           metrics={"bad": len(bad), "bad_ratio": round(len(bad) / max(1, n), 4), "asr_checked": len(sim),
                                    "rework_evidence": {"bad_ids": sorted(bad)}})


@register
class MusicAgent(Agent):
    name = "music"
    role = "Chuẩn bị nhạc nền đủ độ dài theo mood: thư viện có sẵn hoặc tự tạo bằng ACE-Step (local)"

    def run(self, task, ctx):
        from ..core.gen import music_tracks
        total = sum(r.duration + r.line.pause_after for r in ctx.state["rendered"]) + 3
        pm = ctx.proj.music
        bed, files = None, []
        if pm.enabled:
            if pm.generator in ("stableaudio", "acestep", "dummy"):
                extra = pm.mood_extra + (("; " + task.feedback[-1]) if task.feedback else "")
                files = [str(f) for f in music_tracks(pm.mood, total, ctx.cache, pm.generator, pm.track_len, extra.strip("; "))]
            else:
                files = [str(ctx.proj.p(g)) for g in pm.pool]
            bed = A.build_music_bed(files, total, ctx.out / "music_bed.wav", seed=task.attempt, crossfade=pm.crossfade)
        ctx.state["music"] = bed
        return self.report(task, artifacts={"music": str(bed)} if bed else {},
                           metrics={"has_music": bool(bed), "tracks": len(files), "seconds": round(total, 1),
                                    "required": bool(pm.enabled)})


@register
class IllustratorAgent(Agent):
    name = "illustrator"
    role = "Viết prompt minh hoạ cho từng chương (Qwen3) và vẽ ảnh bằng FLUX.1-schnell local"
    uses_llm = True
    SYS = ("You write prompts for an image model to illustrate chapters of a Vietnamese audio story. For each chapter give ONE "
           "English prompt (≤ 60 words) describing a scene that matches the chapter, in Vietnamese setting where relevant. "
           "Never include text, letters, logos, watermarks or real famous people. "
           'Return JSON {"items":[{"chapter":0,"prompt":"..."}]}.')

    def run(self, task, ctx):
        from ..core.gen import image_cached
        sc, v = ctx.proj.story, ctx.proj.video
        chapters = ctx.state.get("chapters", [])
        by_ch: dict[int, str] = {}
        for l in ctx.state["lines"]:
            c = l.meta.get("chapter", 0)
            if len(by_ch.get(c, "")) < 1200:
                by_ch[c] = (by_ch.get(c, "") + " " + l.text).strip()
        fb = ("\nFIX REQUEST: " + task.feedback[-1]) if task.feedback else ""
        if ctx.llm is not None:
            res = ctx.llm.chat_json(self.SYS, f"Style: {sc.image_style}{fb}\n\n" +
                                    "\n\n".join(f"Chapter {i} – {t}:\n{by_ch.get(i, '')}" for i, t in enumerate(chapters)))
            prompts = {int(it.get("chapter", -1)): it.get("prompt", "") for it in res.get("items", [])}
        else:
            prompts = {}
        imgs, missing = [], []
        for i, t in enumerate(chapters):
            pr = prompts.get(i) or f"{t}, {sc.image_style}"
            if sc.image_style not in pr:
                pr = f"{pr}, {sc.image_style}"
            try:
                imgs.append(str(image_cached(pr, ctx.cache, sc.image_engine, 1344, 768, seed=task.attempt)))
            except Exception as e:
                missing.append(f"{i}: {e}"); imgs.append("")
        ctx.state["images"] = imgs
        p = ctx.save_json("illustrations.json", [{"chapter": i, "title": t, "prompt": prompts.get(i, ""), "image": imgs[i]}
                                                 for i, t in enumerate(chapters)])
        return self.report(task, artifacts={"illustrations": str(p)},
                           metrics={"chapters": len(chapters), "images": sum(1 for x in imgs if x), "errors": missing[:3]})


@register
class EditorAgent(Agent):
    name = "editor"
    role = "Dựng: ghép giọng, trộn nhạc (ducking), hình nền lặp, phụ đề, logo kênh, xuất MP4"

    def run(self, task, ctx):
        proj, v, sc = ctx.proj, ctx.proj.video, ctx.proj.story
        voice = ctx.out / "voice.wav"
        cues = A.assemble(ctx.state["rendered"], voice)
        total = duration(voice)
        duck = proj.music.duck_db - 3 * (task.attempt - 1)          # stronger ducking on rework
        mixed = A.mix(voice, ctx.out / "mix.m4a", ctx.state.get("music"), proj.music.gain_db, duck, proj.audio.loudness_lufs)
        sub_cues = S.no_overlap(S.split_long([c for c in cues if c.kind != "Txt"], proj.subs.max_chars))
        srt = S.write_srt(sub_cues, ctx.out / f"{proj.name}.vi.srt")
        wm = watermark_filter(proj.brand.watermark_text, proj.brand.watermark_opacity, v.height)
        files = R.pool([str(proj.p(g)) for g in sc.visual_pool])
        imgs = ctx.state.get("images") or []
        if imgs and all(imgs):
            id2c = {c.line_id: c.start for c in cues}
            starts = [id2c.get(i, 0.0) for i, _ in ctx.state["marks"]] + [total + 2]
            segs = []
            for ci, img in enumerate(imgs):
                dur = max(1.0, starts[ci + 1] - (starts[ci] if ci else 0.0))
                kb = [R.kenburns_clip(img, v, ctx.cache, sc.change_every, wm, seed=k) for k in range(2)]
                segs.append(R.loop_to_length(kb, dur, ctx.out / f"_ch{ci:03d}.mp4", seed=ci))
            bg = R.concat(segs, ctx.out / "bg.mp4")
            final = R.mux(bg, mixed, ctx.out / f"{proj.name}.mp4", srt if proj.subs.srt else None)
            id2 = {c.line_id: c.start for c in cues}
            ctx.state["chapter_marks"] = [(id2.get(i, 0.0), t) for i, t in ctx.state["marks"]]
            ctx.state["sub_cues"] = sub_cues
            return self.report(task, artifacts={"video": str(final), "srt": str(srt), "audio": str(mixed)},
                               metrics={"minutes": round(total / 60, 2), "audio_seconds": round(total, 2), "visual": "chapter_images"})
        if sc.visual_mode == "loop" and files:
            clips = [R.normalize(f, v, ctx.cache, wm) for f in files]
        elif sc.visual_mode == "kenburns" and files:
            clips = [R.kenburns_clip(f, v, ctx.cache, sc.change_every, wm, seed=i) for i, f in enumerate(files)]
        else:
            clips = [R.color_clip(v, ctx.cache, 60, wm=wm)]
        bg = R.loop_to_length(clips, total + 2, ctx.out / "bg.mp4", seed=task.attempt)
        final = R.mux(bg, mixed, ctx.out / f"{proj.name}.mp4", srt if proj.subs.srt else None)
        id2 = {c.line_id: c.start for c in cues}
        ctx.state["chapter_marks"] = [(id2.get(i, 0.0), t) for i, t in ctx.state["marks"]]
        ctx.state["sub_cues"] = sub_cues
        return self.report(task, artifacts={"video": str(final), "srt": str(srt), "audio": str(mixed)},
                           metrics={"minutes": round(total / 60, 2), "audio_seconds": round(total, 2)})


def ebur128(path: str) -> dict:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    tail = p.stderr[p.stderr.rfind("Summary:"):]
    import re
    I = re.search(r"I:\s+(-?[\d.]+) LUFS", tail); TP = re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail)
    return {"I": float(I[1]) if I else None, "TP": float(TP[1]) if TP else None}


@register
class VideoQCAgent(Agent):
    name = "video_qc"
    role = "Kiểm tra bản xuất: độ dài, âm lượng chuẩn -16 LUFS, khoảng lặng, phụ đề chồng nhau"

    def run(self, task, ctx):
        src_task = task.inputs.get("from", "edit")
        video = ctx.artifact(src_task, "video")
        m = {"video_seconds": round(duration(video), 2)}
        m.update({f"loud_{k}": v for k, v in ebur128(video).items()})
        m["max_silence"] = round(qc.longest_silence(Path(video), -50), 2)
        cues = ctx.state.get("sub_cues", [])
        m["sub_overlaps"] = sum(1 for a, b in zip(cues, cues[1:]) if a.end > b.start + 0.01)
        exp = ctx.reports[src_task].metrics.get("audio_seconds")
        m["duration_gap"] = round(abs(m["video_seconds"] - exp), 2) if exp else 0
        return self.report(task, artifacts={"video": video}, metrics=m)


def trim_tags(tags: list, max_n: int = 18, max_chars: int = 450) -> list[str]:
    """First distinct tags within both limits: the LLM is told them but does not count reliably."""
    out, seen, used = [], set(), 0
    for t in tags:
        t = t.strip() if isinstance(t, str) else ""
        if not t or t.lower() in seen or used + len(t) + 1 > max_chars:
            continue
        out.append(t); seen.add(t.lower()); used += len(t) + 1
        if len(out) == max_n:
            break
    return out


@register
class PublisherAgent(Agent):
    name = "publisher"
    role = "Viết tiêu đề, mô tả, thẻ, chương YouTube (Qwen3) và xuất youtube_metadata.json"
    uses_llm = True
    SYS = ("Bạn là biên tập viên YouTube cho kênh truyện nghe/lịch sử tiếng Việt. Viết tiêu đề hấp dẫn nhưng không giật tít sai sự thật "
           "(≤ 95 ký tự), mô tả 3–5 câu tiếng Việt tự nhiên, 12–18 thẻ (cả Việt và Anh, tổng ≤ 450 ký tự), 3–6 hashtag. "
           'Trả về JSON {"title":"...","description":"...","tags":["..."],"hashtags":["..."]}.')

    def run(self, task, ctx):
        pub = ctx.proj.publish.model_copy(deep=True)
        if ctx.llm is not None and task.inputs.get("llm", True):
            sample = " ".join(l.text for l in ctx.state.get("lines", [])[:12])[:2500]
            fb = ("\nYÊU CẦU SỬA: " + task.feedback[-1]) if task.feedback else ""
            res = ctx.llm.chat_json(self.SYS, f"Tiêu đề gợi ý: {pub.title}\n"
                                              f"Các chương: {ctx.state.get('chapters')}\nTrích đoạn: {sample}{fb}")
            pub.title = res.get("title") or pub.title
            pub.description_header = res.get("description") or pub.description_header
            pub.tags = trim_tags(res.get("tags") or []) or pub.tags
            pub.hashtags = res.get("hashtags") or pub.hashtags
        p = P.write_metadata(pub, ctx.state.get("chapter_marks", []), ctx.out,
                             "Giọng đọc được tạo bằng AI (VieNeu-TTS).")
        meta = json.loads(p.read_text(encoding="utf-8"))
        artifacts, text = {"metadata": str(p)}, ctx.out / "lines.jsonl"
        if text.exists():
            artifacts["story_text"] = str(text)         # evidence for the "honest" criterion
        return self.report(task, artifacts=artifacts,
                           metrics={"title_len": len(meta["title"]), "tags_len": sum(len(t) + 1 for t in meta["tags"]),
                                    "chapters": len(meta["chapters"])})
