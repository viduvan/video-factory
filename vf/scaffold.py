"""Tạo dự án mới từ mẫu trong examples/. Dùng chung cho dòng lệnh và VF Studio."""
from __future__ import annotations
import re, shutil
from pathlib import Path
from .core.yamlset import update

EXAMPLES = Path(__file__).resolve().parent.parent / "examples"
MOTION = {"general": ("motion_demo", "edu-navy"), "history": ("history_demo", "history-archive"), "3d": ("bach_dang_3d", "history-lacquer")}
SKIP = shutil.ignore_patterns("out", ".vfcache", "ban_xuat", "tts_inbox", "__pycache__")


def copy(name: str, dest: Path) -> Path:
    shutil.copytree(EXAMPLES / name, dest, ignore=SKIP); return dest / "project.yaml"


def motion(dest: Path, template: str = "general", style: str = "") -> str:
    src, default = MOTION[template]; y = copy(src, dest); style = style or default
    y.write_text(update(y.read_text(encoding="utf-8"), {"name": dest.name, "motion.style": style}), encoding="utf-8")
    m = dest / "motion.json"; m.write_text(re.sub(r'\n  "style": "[a-z-]+",', "", m.read_text(encoding="utf-8")), encoding="utf-8")
    return style


def create(kind: str, dest: Path, title: str, template: str = "general") -> None:
    """kind: docu | motion | puppet. Tên phim vào phần đăng tải, giọng mặc định là VieNeu trên máy."""
    try:
        if kind == "motion":
            motion(dest, template)
        elif kind in ("docu", "puppet"):
            copy(f"{kind}_demo", dest)
        else:
            raise ValueError("Không có loại dự án này")
        y = dest / "project.yaml"; ch = {"name": dest.name, "publish.title": title, "tts.narrator.provider": "vieneu", "tts.narrator.voice": "Thiện Minh"}
        if kind == "docu":
            ch["docu.topic"] = title; (dest / "clips").mkdir(exist_ok=True); n = dest / "research/notes.md"; n.parent.mkdir(exist_ok=True)
            if not n.exists():
                n.write_text("", encoding="utf-8")
        y.write_text(update(y.read_text(encoding="utf-8"), ch), encoding="utf-8")
    except Exception:
        shutil.rmtree(dest, ignore_errors=True); raise
