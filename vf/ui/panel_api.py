"""API bảng điều khiển docu, motion, puppet. Logic nằm ở vf/panel.py; việc nặng do lệnh vf làm trong hàng đợi."""
from __future__ import annotations
import re, tempfile
from pathlib import Path
from typing import Callable
from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from ..core.ffmpeg import has_audio, has_video
from ..core.gen import MOOD_PROMPTS
from ..panel import VIDEO, Panel, kind_of
from ..core.tts.providers.inbox import EXTS
from ..voice.library import Library
from .story_api import MOODS

STYLES = {"history-archive": "Hồ sơ lưu trữ", "history-lacquer": "Sơn mài", "edu-navy": "Xanh đậm", "whiteboard": "Bảng trắng", "paper-cutout": "Giấy cắt", "cinematic-dark": "Điện ảnh tối", "compare-split": "So sánh hai nửa"}
TITLE = {"dung": "dựng phim", "doi": "đội agent làm việc", "anh_mau": "ảnh mẫu từng cảnh", "review": "đóng gói review"}


class Settings(BaseModel):
    etag: str
    doi: dict


class Text(BaseModel):
    ten: str
    etag: str
    chu: str = Field(max_length=2_000_000)


class Job(BaseModel):
    viec: str = Field(pattern="^(dung|doi|anh_mau|review)$")


class Verdict(BaseModel):
    ok: bool
    ghi_chu: str = Field(default="", max_length=2000)
    hash: str


def need_mb(p: Panel, viec: str) -> int:
    """VRAM cần có trước khi chạy (đo 28/12/2026, xem jobs.NEED_MB)."""
    if viec == "doi":
        return 12000
    c = p.proj; tts = c.tts.narrator.provider.split(",")[0]
    return max(4000 if tts == "vieneu" and viec != "review" and not (viec == "anh_mau" and p.kind == "puppet") else 0, 4500 if viec == "dung" and c.music.enabled and c.music.generator in ("stableaudio", "acestep") and p.kind != "docu" else 0)


def router(projects: Path, q, save_upload: Callable) -> APIRouter:
    r = APIRouter(prefix="/api/p/{slug}/vf"); lib = Library(projects)

    def panel(slug: str, write: bool = False) -> Panel:
        d = projects / slug
        if not re.fullmatch(r"[^/\\]+", slug) or slug[0] in "._" or d.is_symlink() or not d.is_dir() or not kind_of(d):
            raise HTTPException(404, "Không tìm thấy dự án")
        if write and q.active(slug):
            raise ValueError("Dự án đang chạy. Hãy đợi xong hoặc bấm Dừng trước")
        return Panel(d)

    def voices() -> list[dict]:
        """Giọng VieNeu: giá trị ghi vào project.yaml là tên giọng có sẵn hoặc đường dẫn mẫu nhân bản."""
        return [{"gia_tri": lib.resolve(v["ref"]).get("ref_audio") or v["name"], "ten": v["name"] + (f" (giọng của {v['owner']})" if v["kind"] == "clone" else ""), "nhom": v["kind"]} for v in lib.list()]

    def add(p: Panel, viec: str) -> dict:
        return q.add("vf", p.root.name, f"{p.view()['title']}: {TITLE[viec]}", viec=viec, loai_da=p.kind, mb=need_mb(p, viec), trang="")

    @r.get("")
    def view(slug: str):
        return {**panel(slug).view(), "giong_co": voices(), "ten_kieu": STYLES, "moods": {k: MOODS.get(k, k) for k in MOOD_PROMPTS}, "dang_chay": q.active(slug)}

    @r.put("")
    def save(slug: str, b: Settings):
        return {"etag": panel(slug, True).save(b.doi, b.etag)}

    @r.get("/tep")
    def read(slug: str, ten: str):
        return panel(slug).read(ten)

    @r.put("/tep")
    def write(slug: str, b: Text):
        return {"etag": panel(slug, True).write(b.ten, b.chu, b.etag)}

    @r.post("/viec", status_code=202)
    def job(slug: str, b: Job):
        p = panel(slug, True); c = p.proj
        if b.viec == "doi":
            if p.kind != "docu":
                raise ValueError("Chỉ dự án docu có đội agent")
            if not any((f := p.root / s).exists() and f.read_text(encoding="utf-8").strip() for s in c.docu.sources):
                raise ValueError("Đội agent chỉ viết từ tài liệu bạn đưa. Hãy nhập Tài liệu nguồn ở mục Nội dung trước")
            if p.pending():
                raise ValueError("Có phần đang chờ bạn duyệt")
        if b.viec == "anh_mau" and p.kind == "docu":
            raise ValueError("Dự án docu không có ảnh mẫu")
        if b.viec == "dung" and p.kind == "docu" and (lack := [x["id"] for x in p.view()["canh"] if not x["co"]]):
            raise ValueError(f"Còn {len(lack)} cảnh thiếu clip: {', '.join(lack[:8])}")
        if b.viec == "review" and not p.film():
            raise ValueError("Chưa có phim để review. Hãy dựng phim trước")
        return add(p, b.viec)

    @r.post("/duyet", status_code=202)
    def decide(slug: str, b: Verdict):
        p = panel(slug, True); p.decide(b.ok, b.ghi_chu, b.hash)
        return add(p, "doi")                                               # duyệt hoặc trả về xong thì đội agent làm tiếp ngay

    @r.post("/giong", status_code=201)
    def voice(slug: str, file: UploadFile = File(...)):
        p = panel(slug, True)
        with tempfile.TemporaryDirectory() as d:
            f = save_upload(file, Path(d), set(EXTS))
            if not has_audio(f):
                raise ValueError("File này không có tiếng")
            return {"id": p.take_voice(file.filename, f)}

    @r.post("/clip/{sid}", status_code=201)
    def clip(slug: str, sid: str, file: UploadFile = File(...)):
        p = panel(slug, True); f = save_upload(file, p.root / ".vfui/tai_len", VIDEO)
        try:
            if not has_video(f):
                raise ValueError("File này không có hình")
            return {"file": p.take_clip(sid, f)}
        finally:
            f.unlink(missing_ok=True)
    return r
