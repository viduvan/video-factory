"""Text -> chapters -> paragraphs -> TTS-sized chunks (Lines)."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from pathlib import Path
from ..core.tts import Line

CUES = ("cười", "thở dài", "hắng giọng")          # sắc thái VieNeu v3 đọc được, viết trong ngoặc vuông: không phải tên vai
CUE_TAG = re.compile(r"\[(?:" + "|".join(CUES) + r")\]\s*", re.I)
ROLE_TAG = re.compile(r"^\[(?!(?:" + "|".join(CUES) + r")\])(?P<role>[^\]]{1,30})\]\s*(?P<text>.+)$", re.I)   # "[Lan] Em đi đây." -> role Lan


@dataclass
class Chapter:
    title: str
    paragraphs: list[str] = field(default_factory=list)


def read_text(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        return read_docx(path)
    return decode(path.read_bytes())


def decode(raw: bytes) -> str:
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("File chữ không phải UTF-8. Hãy lưu lại dạng UTF-8 (hoặc .docx) rồi mở lại") from None


def read_docx(path) -> str:
    """Mỗi đoạn Word thành một đoạn truyện. Chỉ dùng thư viện chuẩn."""
    import zipfile
    from xml.etree import ElementTree as ET
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    try:
        with zipfile.ZipFile(path) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > 200_000_000:
                raise ValueError("File Word quá lớn")
            body = ET.fromstring(z.read(info)).find(f"{w}body")
    except (zipfile.BadZipFile, KeyError, ET.ParseError):
        raise ValueError("Không đọc được file Word này (cần .docx)") from None
    out = []
    for p in body.iter(f"{w}p"):
        t = "".join(x.text or "" if x.tag == f"{w}t" else "\n" if x.tag in (f"{w}br", f"{w}cr") else " " if x.tag == f"{w}tab" else "" for x in p.iter())
        out += [s.strip() for s in t.split("\n") if s.strip()]
    return "\n\n".join(out)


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
