"""YouTube metadata: chapters, description, tags (upload adapter later)."""
from __future__ import annotations
import json
from pathlib import Path


def ts(sec: float) -> str:
    s = int(sec)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def chapters(marks: list[tuple[float, str]], min_gap: float = 10) -> list[tuple[float, str]]:
    out = []
    for t, name in sorted(marks):
        if not out:
            out.append((0.0, name)); continue
        if t - out[-1][0] >= min_gap:
            out.append((t, name))
    return out if len(out) >= 3 else []   # YouTube needs >=3 chapters starting at 0:00


def write_metadata(pcfg, marks, out_dir: Path, ai_note: str = "") -> Path:
    ch = chapters(marks)
    desc = [pcfg.description_header.strip(), ""]
    if ch:
        desc += ["⏱ NỘI DUNG"] + [f"{ts(t)} {n}" for t, n in ch] + [""]
    if pcfg.ai_disclosure and ai_note:
        desc += [f"📌 {ai_note}", ""]
    if pcfg.hashtags:
        desc.append(" ".join("#" + h.lstrip("#") for h in pcfg.hashtags))
    meta = {"title": pcfg.title[:100], "description": "\n".join(desc).strip(), "tags": pcfg.tags,
            "language": pcfg.language, "chapters": [[t, n] for t, n in ch]}
    tags_len = sum(len(t) + 1 for t in pcfg.tags)
    if tags_len > 500:
        meta["warning"] = f"tags {tags_len}/500 chars – trim before upload"
    p = out_dir / "youtube_metadata.json"
    p.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "youtube_description.txt").write_text(meta["description"], encoding="utf-8")
    return p
