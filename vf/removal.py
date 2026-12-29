"""Xoá hẳn một dự án: thư mục của nó và mọi dòng, file trong kho tư liệu mà không dự án nào khác dùng."""
from __future__ import annotations
import shutil, uuid
from pathlib import Path
from . import release
from .core import kho
from .core.log import get
from .voice import files as F

log = get("vf.xoa")
TRASH = ".xoa_"                                          # đổi tên trước rồi mới xoá: dừng giữa chừng không để lại dự án dở


def users(projects: Path, slug: str) -> list[str]:
    """Phim khác đang lấy hình, nhạc trong thư mục dự án này (đường dẫn ../<slug>/…)."""
    out = []
    for f in sorted([*projects.glob("[!._]*/phim.json"), *projects.glob("[!._]*/project.yaml")]):
        t = f.read_text(encoding="utf-8")
        if f.parent.name != slug and (f"../{slug}/" in t or f"{projects / slug}/" in t):
            out.append(f.parent.name)
    return list(dict.fromkeys(out))


def summary(d: Path, title: str, locked: bool) -> dict:
    files = [s for p in d.rglob("*") if not p.is_symlink() and p.is_file() and (s := p.stat())]
    n, size = kho.Kho(kho.folder(d.parent)).only(d)
    v = len(release.versions(d))
    return {"ten": title, "chot": locked, "luot": len(list((d / "giong/luot").glob("*/*.wav"))), "ban_xuat": v, "kho": n,
            "byte": size + sum(s.st_size for s in files if s.st_nlink == 1), "dang_dung": users(d.parent, d.name), "go_ten": locked or v > 0}


def remove(d: Path) -> int:
    """Trả về số tư liệu đã bỏ khỏi cơ sở dữ liệu."""
    if L := users(d.parent, d.name):
        raise F.Conflict(f"Chưa xoá được: {', '.join(L)} đang dùng hình hoặc nhạc trong dự án này")
    bin_ = d.with_name(f"{TRASH}{uuid.uuid4().hex[:8]}")
    d.rename(bin_)
    try:
        n = kho.Kho(kho.folder(d.parent)).drop(d)
    except Exception:
        bin_.rename(d); raise
    shutil.rmtree(bin_, onerror=lambda _, p, e: log.warning("chưa xoá được %s: %s", p, e[1]))
    return n


def sweep(projects: Path) -> None:
    """Dọn phần còn sót khi máy tắt giữa lúc xoá."""
    for d in projects.glob(TRASH + "*"):
        shutil.rmtree(d, ignore_errors=True)


def drop_version(root: Path, n: int, locked_n: int | None) -> None:
    v = next((x for x in release.versions(root) if x["n"] == n), None)
    if v is None:
        raise ValueError("Không có bản xuất này")
    if locked_n == n:
        raise ValueError("Đây là bản đã chốt")
    with F.lock(root):
        info = (root / v["file"]).with_suffix(".json")
        for f in (info, root / v["file"], root / v["srt"]):       # json trước: mất json nghĩa là không còn bản này
            f.unlink(missing_ok=True)
    kho.of(root).forget_file(root / v["file"])
