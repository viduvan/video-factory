"""Các bản xuất của một phim: ban_xuat/v<N>_<tên>.mp4|.m4a|.vi.srt|.json. Mỗi lần xuất là một bản mới."""
from __future__ import annotations
import re, shutil, time
from pathlib import Path
from .voice import files as F
from .voice.library import slugify


def folder(root: Path) -> Path:
    out = root / "ban_xuat"; out.mkdir(exist_ok=True)
    for d in out.glob(".tam_*"):                              # còn sót khi máy tắt giữa chừng
        if d.stat().st_mtime < time.time() - 6 * 3600:
            shutil.rmtree(d, ignore_errors=True)
    return out


def versions(root: Path) -> list[dict]:
    return sorted((F.read_json(p) for p in (root / "ban_xuat").glob("v*.json")), key=lambda r: -r["n"])


def add(root: Path, name: str, film: Path, srt: Path, info: dict) -> dict:
    """Chuyển bản vừa dựng vào ban_xuat; json ghi sau cùng: có json nghĩa là bản đã trọn vẹn."""
    out = folder(root)
    with F.lock(root):
        n = max([int(m[1]) for p in out.iterdir() if (m := re.match(r"v(\d+)_", p.name))], default=0) + 1
        stem = f"v{n}_{slugify(name) or 'phim'}"
        info = {"n": n, "ten": name, "file": f"ban_xuat/{stem}{film.suffix}", "srt": f"ban_xuat/{stem}.vi.srt", **info, "luc": time.strftime("%Y-%m-%d %H:%M")}
        film.replace(out / f"{stem}{film.suffix}"); srt.replace(out / f"{stem}.vi.srt")
        F.write_json(out / f"{stem}.json", info)
    return info
