"""API sửa dự án: đổi tên, xoá dự án, xoá bản xuất, thêm – sửa – đổi chỗ – xoá chương. Logic ở vf/removal.py và vf/story/chapters.py."""
from __future__ import annotations
import re, unicodedata
from pathlib import Path
from typing import Callable
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from .. import removal
from ..panel import Panel, kind_of
from ..story import chapters
from ..voice import files as F
from ..voice.store import Store, is_project


class Name(BaseModel):
    ten: str = Field(max_length=120)


class Drop(BaseModel):
    ten: str = Field(default="", max_length=200)


class Chapter(BaseModel):
    viec: str = Field(pattern="^(them|sua|doi|xoa)$")
    etag: str
    ch: int = -1
    toi: int = -1
    ten: str = Field(default="", max_length=200)
    text: str = Field(default="", max_length=5_000_000)


BUSY = "Dự án này còn việc trong hàng đợi. Hãy đợi xong hoặc bấm Dừng trước"
same = lambda a, b: unicodedata.normalize("NFC", " ".join(a.split())).casefold() == unicodedata.normalize("NFC", " ".join(b.split())).casefold()   # noqa: E731


def router(projects: Path, store: Callable[[str], Store], q) -> APIRouter:
    r = APIRouter(prefix="/api/p/{slug}")

    def about(slug: str) -> tuple[Path, str, bool]:
        """Chỉ nhận dự án có trong danh sách; thư mục lạ trong projects/ không xoá được từ đây."""
        d = projects / slug
        if not re.fullmatch(r"[^/\\]+", slug) or slug[0] in "._" or d.is_symlink() or not d.is_dir() or not (is_project(d) or kind_of(d)):
            raise HTTPException(404, "Không tìm thấy dự án")
        try:
            if is_project(d):
                s = Store(d); return d, s.title, s.locked
            return d, Panel(d).row()["title"], False
        except Exception:                                                # cấu hình hỏng vẫn xoá được
            return d, slug, False

    def idle(slug: str) -> None:
        if q.active(slug):
            raise F.Conflict(BUSY)

    @r.put("/ten")
    def rename(slug: str, b: Name):
        name = " ".join(b.ten.split())
        if not name:
            raise ValueError("Hãy đặt tên")
        d, _, _ = about(slug)
        if is_project(d):
            store(slug).rename(name)
        else:
            idle(slug); p = Panel(d); p.save({"publish.title": name}, F.etag(p.yaml))
        return {"ok": True}

    @r.get("/xoa")
    def before(slug: str):
        return removal.summary(*about(slug))

    @r.post("/xoa")
    def delete(slug: str, b: Drop):
        d, title, locked = about(slug); idle(slug)
        if removal.summary(d, title, locked)["go_ten"] and not same(b.ten, title):
            raise ValueError("Hãy gõ đúng tên dự án để xác nhận")
        n = removal.remove(d); q.drop(slug)
        return {"kho": n}

    @r.delete("/ban_xuat/{n}")
    def drop_version(slug: str, n: int):
        s = store(slug); s._writable(); idle(slug)
        removal.drop_version(s.root, n, (s.info.get("chot") or {}).get("n")); return {"ok": True}

    # ---------- chương ----------
    @r.get("/chuong/{ch}")
    def chapter(slug: str, ch: int):
        return chapters.read(store(slug), ch)

    @r.post("/chuong")
    def change(slug: str, b: Chapter):
        if not (b.viec == "them" and b.toi < 0):                         # việc đang chờ nhớ chương theo số thứ tự
            idle(slug)
        return chapters.edit(store(slug), **b.model_dump())
    return r
