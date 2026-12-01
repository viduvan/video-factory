"""SRT / ASS writers. Txt (on-screen titles) are clamped to their scene and faded."""
from __future__ import annotations
import re, textwrap
from pathlib import Path
from .audio import Cue


def _srt_ts(x: float) -> str:
    ms = int(round(max(0, x) * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def _ass_ts(x: float) -> str:
    x = max(0, x)
    return f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}"


def split_long(cues: list[Cue], max_chars: int) -> list[Cue]:
    """Split long cues at sentence/comma boundaries, time proportional to length."""
    out = []
    for c in cues:
        if len(c.text) <= max_chars or c.kind == "Txt":
            out.append(c); continue
        parts = [p.strip() for p in re.split(r"(?<=[.!?…;:,])\s+", c.text) if p.strip()]
        chunks, cur = [], ""
        for p in parts:
            if cur and len(cur) + 1 + len(p) > max_chars:
                chunks.append(cur); cur = p
            else:
                cur = f"{cur} {p}".strip()
        if cur:
            chunks.append(cur)
        total = sum(len(x) for x in chunks)
        t = c.start
        for x in chunks:
            d = (c.end - c.start) * len(x) / total
            out.append(Cue(t, t + d, x, c.kind, c.role, c.line_id)); t += d
    return out


def no_overlap(cues: list[Cue], gap: float = 0.05) -> list[Cue]:
    bottom = sorted([c for c in cues if c.kind != "Txt"], key=lambda c: c.start)
    for a, b in zip(bottom, bottom[1:]):
        if a.end > b.start - gap:
            a.end = max(a.start + 0.3, b.start - gap)
    return sorted(cues, key=lambda c: c.start)


def write_srt(cues: list[Cue], path: Path, include_txt: bool = False, wrap: int = 42) -> Path:
    rows = [c for c in cues if include_txt or c.kind != "Txt"]
    with open(path, "w", encoding="utf-8") as f:
        for i, c in enumerate(rows, 1):
            body = "\n".join(textwrap.wrap(c.text, wrap)) or c.text
            f.write(f"{i}\n{_srt_ts(c.start)} --> {_srt_ts(c.end)}\n{body}\n\n")
    return path


def write_ass(cues: list[Cue], path: Path, cfg, w: int, h: int) -> Path:
    s = cfg.size * h // 720
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Narr,{cfg.font},{s},{cfg.narr_color},&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2,1,2,60,60,40,1
Style: Dial,{cfg.font},{s},{cfg.dial_color},&H000000FF,&H00000000,&H80000000,0,1,0,0,100,100,0,0,1,2,1,2,60,60,40,1
Style: Txt,{cfg.font},{int(s*0.87)},&H00FFFFFF,&H000000FF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,2,1,8,60,60,40,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    fad = {"Txt": r"{\fad(600,500)}", "Narr": r"{\fad(200,200)}", "Dial": r"{\fad(150,150)}"}
    with open(path, "w", encoding="utf-8") as f:
        f.write(head)
        for c in sorted(cues, key=lambda c: c.start):
            f.write(f"Dialogue: 0,{_ass_ts(c.start)},{_ass_ts(c.end)},{c.kind},,0,0,0,,{fad[c.kind]}{c.text}\n")
    return path


def clamp_to_scenes(cues: list[Cue], scene_spans: list[tuple[float, float]], min_len: float = 3.5) -> list[Cue]:
    """Keep each Txt inside the visible part of one scene; move to next scene if too short."""
    out = []
    for c in cues:
        if c.kind != "Txt":
            out.append(c); continue
        L = c.end - c.start
        i = max([k for k, (a, _) in enumerate(scene_spans) if a <= c.start + 0.3] or [0])
        while True:
            a, b = scene_spans[i]
            s, e = max(c.start, a), min(c.end, b)
            need = min(min_len, 0.6 * (b - a))
            if e - s >= need or i + 1 >= len(scene_spans):
                break
            i += 1
            c = Cue(scene_spans[i][0], scene_spans[i][0] + L, c.text, "Txt")
        out.append(Cue(s, e, c.text, "Txt"))
    return out
