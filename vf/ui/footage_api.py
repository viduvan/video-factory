"""API phim tư liệu: hình, nhạc, chữ, xuất. Logic nằm ở vf/footage."""
from __future__ import annotations
from pathlib import Path
from typing import Callable
from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from ..core.ffmpeg import duration, has_audio, has_video
from ..core.gen import MOOD_PROMPTS
from ..footage import dohoa, sua, tai
from ..motion import STYLES_DIR
from ..story import studio
from ..voice.library import slugify
from ..voice.store import Store
from .story_api import MOODS

STYLES = {"history-archive": "Hồ sơ lưu trữ", "history-lacquer": "Sơn mài", "edu-navy": "Xanh đậm", "whiteboard": "Bảng trắng", "paper-cutout": "Giấy cắt", "cinematic-dark": "Điện ảnh tối", "compare-split": "So sánh hai nửa"}


class Edit(BaseModel):
    etag: str
    sua: dict


class Graphic(BaseModel):
    ten: str = Field(min_length=1, max_length=80)
    canh: dict
    kieu: str = ""


class Job(BaseModel):
    kind: str = Field(pattern="^(nhac|xuat|xem_thu|dang|tai|nhap)$")
    chs: list[int] | None = None
    name: str = Field(default="", max_length=80)
    link: str = Field(default="", max_length=300)
    mood: str = "history"
    extra: str = Field(default="", max_length=200)


def router(projects: Path, store: Callable[[str], Store], q, save_upload: Callable) -> APIRouter:
    r = APIRouter(prefix="/api/p/{slug}/phim")

    def film(slug: str, write: bool = False) -> Store:
        s = store(slug)
        if s.kind != "tulieu":
            raise HTTPException(404, "Không tìm thấy phim")
        if write:
            s._writable()
        return s

    @r.get("")
    def view(slug: str):
        s = film(slug)
        return {**sua.view(s, projects), "publish": studio.publish_info(s), "moods": {k: MOODS.get(k, k) for k in MOOD_PROMPTS}, "styles": {p.stem: STYLES.get(p.stem, p.stem) for p in sorted(STYLES_DIR.glob("*.css"))}}

    @r.put("")
    def edit(slug: str, b: Edit):
        return {"etag": sua.save(film(slug, True), b.sua, b.etag, projects)}

    @r.get("/khung")
    def frame(slug: str, nguon: str, giay: float = 0, cat: str = "", goc: bool = False):
        return FileResponse(sua.frame(film(slug), nguon, giay, cat, goc), headers={"Cache-Control": "private, max-age=600"})

    @r.post("/do_hoa", status_code=201)
    def add_graphic(slug: str, b: Graphic):
        c = dohoa.clean(b.canh)
        return {"nguon": sua.add_source(film(slug, True), b.ten, canh=c, khong_ghi=True, **({"kieu": sua._style(b.kieu)} if b.kieu else {}))}

    @r.post("/file/{kind}", status_code=201)
    def add_file(slug: str, kind: str, file: UploadFile = File(...)):
        s = film(slug, True)
        if kind not in ("nguon", "nhac", "tieng_dong"):
            raise HTTPException(404, "Không tìm thấy")
        p = save_upload(file, s.root / kind, sua.VIDEO | sua.IMAGE if kind == "nguon" else sua.AUDIO)
        try:
            if kind == "nguon" and not has_video(p):
                raise ValueError("File này không có hình")
            if kind != "nguon" and not has_audio(p) or kind == "nhac" and duration(p) < 9.5:
                raise ValueError("Bản nhạc phải có tiếng và dài ít nhất 10 giây" if kind == "nhac" else "File này không có tiếng")
            rel = f"{kind}/{p.name}"
            return {"file": rel, **({"nguon": sua.add_source(s, Path(file.filename).stem, file=rel)} if kind == "nguon" else {})}
        except Exception:
            p.unlink(missing_ok=True); raise

    @r.post("/nguon/{k}/file", status_code=201)
    def replace(slug: str, k: str, file: UploadFile = File(...)):
        s = film(slug, True); p = save_upload(file, s.root / "nguon", sua.VIDEO | sua.IMAGE)
        try:
            if not has_video(p):
                raise ValueError("File này không có hình")
            return {"bo_cat": sua.replace_source(s, k, f"nguon/{p.name}", Path(file.filename).name)}
        except Exception:
            p.unlink(missing_ok=True); raise

    @r.post("/viec", status_code=202)
    def job(slug: str, b: Job):
        if b.kind == "nhap":                                              # chỉ đọc phim cũ, kể cả phim đã chốt
            s = film(slug)
            if (s.root / "phim.json").exists() or not (s.root / "cong_cu/kich_hinh.py").exists():
                raise ValueError("Phim này không cần chuyển")
            base = f"{slugify(slug)[:30]}_studio"; dst, n = base, 2
            while (projects / dst).exists():
                dst, n = f"{base}_{n}", n + 1
            return q.add("nhap", slug, f"{s.title}: chuyển sang VF Studio", dich=dst)
        s = film(slug, True); names = s.chapters(s.lines())
        if b.kind == "tai":
            return q.add("tai", slug, f"{s.title}: tải video YouTube", link=f"https://www.youtube.com/watch?v={tai.video_id(b.link)}")
        if b.kind == "dang":
            return q.add("dang", slug, f"{s.title}: soạn tiêu đề và mô tả")
        if b.kind == "nhac":
            if b.mood not in MOOD_PROMPTS:
                raise ValueError("Không có không khí nhạc này")
            return q.add("nhac", slug, f"{s.title}: tạo nhạc", mood=b.mood, extra=b.extra, count=1, trang="chu")
        chs = None if b.chs is None else [c for c in names if c in b.chs]
        if chs == []:
            raise ValueError("Chưa chọn chương nào")
        from ..footage.dung import plan
        _, m, bad = plan(s, measure=False)                                # báo lỗi ngay khi bấm, không đợi tới lượt
        heavy = [x["msg"] for x in bad if x.get("nang")]
        if heavy or not m["S"]:
            raise ValueError(heavy[0] if heavy else "Phim chưa có hình nào")
        part = "" if chs is None else f" ({names[chs[0]]}{' tới ' + names[chs[-1]] if len(chs) > 1 else ''})"
        if b.kind == "xem_thu":
            return q.add("xem_thu", slug, f"{s.title}: xem thử{part}", chs=chs)
        return q.add("xuat", slug, f"Xuất {b.name.strip() or s.title}{part}", chs=chs, name=b.name.strip() or s.title)
    return r
