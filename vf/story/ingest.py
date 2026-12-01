"""Text -> chapters -> paragraphs -> TTS-sized chunks (Lines)."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from pathlib import Path
from ..core.tts import Line

ROLE_TAG = re.compile(r"^\[(?P<role>[^\]]{1,30})\]\s*(?P<text>.+)$")   # "[Lan] Em đi đây." -> role Lan


@dataclass
class Chapter:
    title: str
    paragraphs: list[str] = field(default_factory=list)


def read_text(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        raise NotImplementedError("docx: add python-docx reader")   # TODO engine phase
    return path.read_text(encoding="utf-8")


def normalize(t: str) -> str:
    t = t.replace("\r\n", "\n").replace(" ", " ")
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"\.{3,}", "…", t)
    return t.strip()


def split_chapters(text: str, chapter_regex: str) -> list[Chapter]:
    rx = re.compile(chapter_regex, re.M)
    chs: list[Chapter] = []
    cur = Chapter("Mở đầu")
    for block in re.split(r"\n\s*\n", text):
        block = block.strip()
        if not block:
            continue
        first, *rest = block.split("\n", 1)
        if rx.match(first.strip()):
            if cur.paragraphs:
                chs.append(cur)
            cur = Chapter(first.strip())
            if rest and rest[0].strip():
                cur.paragraphs.append(" ".join(rest[0].split()))
        else:
            cur.paragraphs.append(" ".join(block.split()))
    if cur.paragraphs:
        chs.append(cur)
    return chs


def chunk(paragraph: str, max_chars: int) -> list[str]:
    if len(paragraph) <= max_chars:
        return [paragraph]
    sents = re.split(r"(?<=[.!?…])\s+", paragraph)
    out, cur = [], ""
    for s in sents:
        while len(s) > max_chars:                       # pathological long sentence
            cut = s.rfind(",", 0, max_chars)
            cut = cut if cut > max_chars // 2 else max_chars
            out.append((cur + " " + s[:cut + 1]).strip()); cur = ""; s = s[cut + 1:].strip()
        if cur and len(cur) + 1 + len(s) > max_chars:
            out.append(cur); cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        out.append(cur)
    return out


def to_lines(chapters: list[Chapter], max_chars: int, audio_cfg) -> tuple[list[Line], list[tuple[str, str]]]:
    """Returns lines and (first_line_id, chapter_title) marks."""
    lines, marks = [], []
    for ci, ch in enumerate(chapters):
        title_id = f"c{ci:03d}_t"
        if ch.title != "Mở đầu" or ci > 0:
            lines.append(Line(title_id, ch.title, "narrator", audio_cfg.pause_paragraph, {"chapter": ci, "title": True}))
        marks.append((lines[-1].id if lines and lines[-1].meta.get("chapter") == ci else f"c{ci:03d}_p000_00", ch.title))
        for pi, para in enumerate(ch.paragraphs):
            role, text = "narrator", para
            m = ROLE_TAG.match(para)
            if m:
                role, text = m["role"].strip(), m["text"].strip()
            parts = chunk(text, max_chars)
            for k, part in enumerate(parts):
                last_in_para = k == len(parts) - 1
                last_in_ch = last_in_para and pi == len(ch.paragraphs) - 1
                pause = audio_cfg.pause_chapter if last_in_ch else (audio_cfg.pause_paragraph if last_in_para else audio_cfg.pause_sentence)
                lines.append(Line(f"c{ci:03d}_p{pi:03d}_{k:02d}", part, role, pause, {"chapter": ci}))
    return lines, marks
