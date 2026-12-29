"""API dựng video truyện audio: hình, nhạc, xuất, kiểm tra, đăng. Logic nằm ở vf/story/studio.py và assist.py."""
from __future__ import annotations
import tempfile
from pathlib import Path
from typing import Callable
from fastapi import APIRouter, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from ..core.ffmpeg import duration, has_audio, has_video
from ..core.gen import MOOD_PROMPTS
from ..story import ingest, studio
from ..story.presets import list_presets
from ..voice.store import Locked, Store

PRESETS = {"doc-truyen": "Đọc truyện: một người đọc, nhịp vừa", "kich-truyen": "Kịch nhiều vai: nghỉ ngắn giữa các câu", "kinh-di": "Kinh dị: chậm, nghỉ dài, nhạc rợn",
           "sach-noi": "Sách nói: rõ ràng, nhạc rất nhỏ", "thieu-nhi": "Thiếu nhi: chậm, nhạc vui", "truyen-ngan-tap": "Truyện ngắn tập: nghỉ dài giữa các chương"}
MOODS = {"story": "Kể chuyện, đàn guitar và dây", "calm": "Yên bình, piano", "mystery": "Bí ẩn", "horror": "Rợn", "kids": "Thiếu nhi, hộp nhạc", "hopeful": "Hy vọng",
         "vietnamese": "Dân tộc, đàn tranh và đàn bầu", "history": "Lịch sử, trang trọng"}


class Settings(BaseModel):
    nen: dict = {}
    nhac: dict = {}


class Preset(BaseModel):
    name: str


class Roles(BaseModel):
    roles: dict[str, str]


class Picture(BaseModel):
    ch: int
    prompt: str = Field(max_length=600)


class Style(BaseModel):
    style: str = Field(max_length=400)


class Publish(BaseModel):
    title: str = Field(max_length=100)
    description: str = Field(max_length=4000)
    tags: list[str] = Field(max_length=100)
    hashtags: list[str] = Field(max_length=15)


class Job(BaseModel):
    kind: str = Field(pattern="^(vai|anh|nhac|xuat|xem_thu|dang|nhanh)$")
    chs: list[int] | None = None                    # None: mọi chương
    redo: bool = False
    mood: str = "story"
    extra: str = Field(default="", max_length=200)
    count: int = Field(default=1, ge=1, le=5)
    name: str = Field(default="", max_length=80)
    loai: str = Field(default="video", pattern="^(video|am_thanh)$")
    tap: int = Field(default=0, ge=0, le=500)       # > 0: mỗi tập bấy nhiêu chương


class Lock(BaseModel):
    n: int
    da_nghe: bool


def router(store: Callable[[str], Store], q, save_upload: Callable, lib) -> APIRouter:
    r = APIRouter()

    def story(slug: str, write: bool = False, any_kind: bool = False) -> Store:
        s = store(slug)
        if s.kind != "truyen" and not any_kind:                            # chốt, bản sao, nội dung đăng: phim tư liệu dùng chung
            raise HTTPException(404, "Không tìm thấy truyện")
        if write:
            s._writable()
        return s

    @r.get("/api/p/{slug}/dung")
    def build_view(slug: str):
        s = story(slug); lines, todo = s.lines(), {}
        for x in studio.todo(s):
            todo[x["ch"]] = todo.get(x["ch"], 0) + 1
        have = studio.assets(s); st = studio.settings(s)
        for k in ("nen", "nhac"):                                          # file đã bị xoá bên ngoài thì không còn được chọn
            st[k]["files"] = [f for f in st[k]["files"] if f in have[k]]
        pics = studio.pictures(s)
        for p in pics["ch"].values():
            p["file"] = p["file"] if p["file"] and (s.root / p["file"]).exists() else ""
        return {"slug": slug, "title": s.title, "locked": s.locked, "chot": s.info.get("chot"), "settings": st, "assets": have, "pics": pics, "chapters": s.chapters(lines),
                "todo": todo, "preset": s.proj.story.preset, "presets": {k: PRESETS.get(k, k) for k in list_presets()}, "mood": s.proj.music.mood,
                "moods": {k: MOODS.get(k, k) for k in MOOD_PROMPTS}, "versions": studio.versions(s), "publish": studio.publish_info(s),
                "xem_thu": int(p.stat().st_mtime) if (p := s.root / "ban_xuat/xem_thu.mp4").exists() else 0}

    @r.put("/api/p/{slug}/dung")
    def put_settings(slug: str, b: Settings):
        studio.save_settings(story(slug), b.model_dump()); return {"ok": True}

    @r.put("/api/p/{slug}/preset")
    def put_preset(slug: str, b: Preset):
        studio.set_preset(story(slug), b.name); return {"ok": True}

    @r.put("/api/p/{slug}/vai")
    def put_roles(slug: str, b: Roles):
        return {"n": story(slug).set_roles(b.roles, by_user=True)}

    @r.put("/api/p/{slug}/canh")
    def put_picture(slug: str, b: Picture):
        studio.save_picture(story(slug), b.ch, prompt=b.prompt.strip()); return {"ok": True}

    @r.put("/api/p/{slug}/style")
    def put_style(slug: str, b: Style):
        studio.save_style(story(slug), b.style); return {"ok": True}

    @r.put("/api/p/{slug}/dang")
    def put_publish(slug: str, b: Publish):
        studio.save_publish(story(slug, any_kind=True), b.model_dump()); return {"ok": True}

    @r.get("/api/p/{slug}/dang/{n}")
    def get_publish(slug: str, n: int):
        return studio.publish_text(story(slug, any_kind=True), n)

    @r.post("/api/p/{slug}/file/{kind}", status_code=201)
    def add_file(slug: str, kind: str, file: UploadFile = File(...)):
        s = story(slug, True)
        if kind not in ("nhac", "nen"):
            raise HTTPException(404, "Không tìm thấy")
        p = save_upload(file, s.root / kind, studio.AUDIO if kind == "nhac" else studio.IMAGE | studio.VIDEO)
        try:
            if kind == "nhac" and (not has_audio(p) or duration(p) < 3):
                raise ValueError("Bản nhạc phải có tiếng và dài ít nhất 3 giây")
            if kind == "nen" and not has_video(p):
                raise ValueError("File này không có hình")
            rel = f"{kind}/{p.name}"; cur = studio.settings(s)[kind]["files"]
            studio.save_settings(s, {kind: {"files": [f for f in cur if (s.root / f).exists()] + [rel]}})
        except Exception:
            p.unlink(missing_ok=True); raise
        return {"file": rel}

    @r.post("/api/p/{slug}/viec", status_code=202)
    def job(slug: str, b: Job):
        s = story(slug, True); names = s.chapters(s.lines()); chs = [c for c in names if b.chs is None or c in b.chs]
        if not names:
            raise ValueError("Truyện chưa có chữ nào")
        if b.kind == "vai":
            return [q.add("vai", slug, f"{s.title}: đoán vai", **big(s))]
        if b.kind == "nhanh":
            if q.active(slug):
                raise ValueError("Truyện này còn việc trong hàng đợi. Chờ xong rồi bấm lại")
            if not chs:
                raise ValueError("Chưa chọn chương nào")
            pick = None if len(chs) == len(names) else chs
            cfg = s.config(); rows = studio.todo(s, pick)
            for x in rows:
                if not (ref := s.voice_for(x["role"], cfg)):
                    raise ValueError("Hãy chọn giọng đọc trước khi thu")
                lib.resolve(ref)
            if not rows and (n := len(studio.doubtful(s, pick))):
                raise ValueError(f"Còn {n} câu khớp thấp. Nghe rồi đánh dấu đã nghe, hoặc thu lại")
            return [q.add("nhanh", slug, f"{s.title}: làm nhanh", ids=[x["id"] for x in rows], loai=b.loai, chs=pick, name=b.name.strip() or studio.name_for(s, pick))]
        if b.kind == "dang":
            return [q.add("dang", slug, f"{s.title}: soạn tiêu đề và mô tả", **big(s))]
        if b.kind == "nhac":
            if b.mood not in MOOD_PROMPTS:
                raise ValueError("Không có không khí nhạc này")
            return [q.add("nhac", slug, f"{s.title}: tạo {b.count} bản nhạc", mood=b.mood, extra=b.extra, count=b.count)]
        if not chs:
            raise ValueError("Chưa chọn chương nào")
        if b.kind == "anh":
            if not b.redo:
                have = studio.pictures(s)["ch"]
                chs = [c for c in chs if not (have.get(str(c), {}).get("file") and (s.root / have[str(c)]["file"]).exists())]
            if not chs:
                raise ValueError("Mọi chương đã có ảnh")
            return [q.add("anh", slug, f"{s.title}: vẽ {len(chs)} ảnh", chs=chs, redo=b.redo)]
        if b.kind == "xem_thu":
            return [q.add("xem_thu", slug, f"{s.title}: xem thử", chs=chs[:1] if b.chs is None else chs)]
        ready(s, chs)
        groups = [chs[i:i + b.tap] for i in range(0, len(chs), b.tap)] if b.tap else [chs]
        name = b.name.strip() or (s.title if b.tap else studio.name_for(s, chs))
        out = []
        for k, g in enumerate(groups, 1):
            t = f"{name} – Tập {k}" if len(groups) > 1 else name
            out.append(q.add("xuat", slug, f"Xuất {t}", chs=g, name=t, loai=b.loai))
        return out

    def big(s: Store) -> dict:
        """Dự án tự chọn model lớn trong project.yaml thì cần nhiều VRAM hơn."""
        return {"mb": 12000} if "14b" in s.proj.llm.model else {}

    def ready(s: Store, chs: list[int]) -> None:
        """Báo lỗi ngay khi bấm Xuất, không đợi tới lượt trong hàng đợi."""
        n = len(studio.todo(s, chs))
        if n:
            raise ValueError(f"Còn {n} câu chưa thu hoặc cần thu lại")

    @r.post("/api/p/{slug}/chot")
    def lock(slug: str, b: Lock):
        if not b.da_nghe:
            raise ValueError("Hãy nghe hết video trước khi chốt")
        s = story(slug, True, True)
        if q.active(slug):
            raise Locked("Dự án này còn việc trong hàng đợi")
        studio.lock_version(s, b.n); return {"ok": True}

    @r.post("/api/p/{slug}/ban_sao", status_code=201)
    def copy(slug: str):
        return {"slug": studio.duplicate(story(slug, any_kind=True))}

    @r.post("/api/convert")
    def convert(file: UploadFile = File(...)):
        """Đọc chữ trong .txt/.docx để đưa vào ô nhập truyện."""
        raw, ext = file.file.read(50_000_001), Path(file.filename or "").suffix.lower()
        if len(raw) > 50_000_000:
            raise ValueError("File lớn hơn 50 MB")
        if ext != ".docx":
            if ext not in (".txt", ".md"):
                raise ValueError("Chỉ nhận .txt hoặc .docx")
            return {"text": ingest.decode(raw)}
        with tempfile.NamedTemporaryFile(suffix=".docx") as f:
            f.write(raw); f.flush()
            return {"text": ingest.read_docx(f.name)}
    return r
