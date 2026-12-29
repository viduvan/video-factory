"""API của VF Studio. Chỉ phục vụ máy này; mọi logic giọng nằm ở vf/voice."""
from __future__ import annotations
import contextlib, re, threading, uuid
from pathlib import Path
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from ..core.ffmpeg import FFmpegError, duration, has_audio
from ..voice.files import Conflict, write_json, write_text
from ..voice.library import Library, slugify
from ..voice.store import Locked, Store, is_project
from .. import removal, scaffold
from ..core import kho
from ..core.log import get
from ..panel import KINDS, Panel, kind_of
from .jobs import Queue, gpu
from .edit_api import router as edit_router
from .kho_api import router as kho_router
from .panel_api import router as panel_router
from .footage_api import router as footage_router
from .story_api import router as story_router

log = get("vf.ui")
STATIC = Path(__file__).parent / "static"
FONTS = Path(__file__).resolve().parents[1] / "motion" / "fonts"
MEDIA = {".wav", ".mp3", ".m4a", ".ogg", ".flac", ".mp4", ".mov", ".mkv", ".webm", ".jpg", ".jpeg", ".png", ".webp", ".srt"}
SOUND = {".wav", ".mp3", ".m4a", ".ogg", ".flac", ".mp4", ".mov", ".mkv", ".webm"}
MAX_UPLOAD = 2 * 1024 ** 3
SAMPLE = "Xin chào, đây là giọng đọc thử. Ngày xưa, ở một ngôi làng nhỏ bên bờ sông Hồng, có một cậu bé tên là An."
STORY_YAML = """name: {slug}
type: story
story:
  source: input/truyen.txt
  preset: doc-truyen
  visual_mode: color
tts:
  narrator: {{provider: vieneu}}
music:
  generator: stableaudio
  track_len: 120
brand:
  watermark_text: ["ChimSe", "@kentv2194"]
"""

FILM_YAML = """name: {slug}
type: footage
brand:
  watermark_text: ["ChimSe", "@kentv2194"]
"""


class NewProject(BaseModel):
    kind: str = Field(pattern="^(tulieu|truyen|docu|motion|puppet)$")
    mau: str = Field(default="general", pattern="^(general|history|3d)$")          # mẫu của motion
    title: str = Field(min_length=1, max_length=120)
    text: str = Field(default="", max_length=5_000_000)


class Lines(BaseModel):
    etag: str
    lines: list[dict]


class Text(BaseModel):
    etag: str
    text: str = Field(max_length=5_000_000)


class Config(BaseModel):
    voice: str | None = None
    roles: dict[str, str] | None = None
    pron: dict[str, str] | None = None
    toc_do: float | None = Field(default=None, ge=0.7, le=1.5)


class Record(BaseModel):
    ids: list[str] = []
    mode: str = Field(default="ids", pattern="^(ids|thieu|tat_ca)$")


class Take(BaseModel):
    n: str


class Heard(BaseModel):
    ok: bool


class NewVoice(BaseModel):
    source: str
    start: float
    end: float
    name: str
    owner: str
    consent: bool


class Try(BaseModel):
    voice: str
    text: str = Field(default=SAMPLE, min_length=1, max_length=400)


class Move(BaseModel):
    delta: int


def bulk_lines(text: str) -> list[dict]:
    """Mỗi dòng một câu, dòng trống sang chương mới."""
    out, ch = [], 0
    for block in re.split(r"\n\s*\n", text.strip()):
        rows = [r.strip() for r in block.splitlines() if r.strip()]
        out += [{"ch": ch, "t": r} for r in rows]
        ch += bool(rows)
    return out


def save_upload(file: UploadFile, folder: Path, exts: set[str]) -> Path:
    """Chép file tải lên vào folder, tên không trùng; hỏng giữa chừng thì không để lại gì."""
    ext = Path(file.filename or "").suffix.lower()
    if ext not in exts:
        raise ValueError(f"Chỉ nhận file {', '.join(sorted(exts))}")
    folder.mkdir(parents=True, exist_ok=True)
    p, size = folder / f"{slugify(Path(file.filename).stem) or 'file'}_{uuid.uuid4().hex[:6]}{ext}", 0
    try:
        with open(p, "wb") as f:
            while chunk := file.file.read(1 << 20):
                size += len(chunk)
                if size > MAX_UPLOAD:
                    raise ValueError("File lớn hơn 2 GB")
                f.write(chunk)
    except Exception:
        p.unlink(missing_ok=True); raise
    return p


def create_app(projects: Path, port: int = 8787) -> FastAPI:
    projects = Path(projects).resolve(); projects.mkdir(parents=True, exist_ok=True)
    q, lib = Queue(projects), Library(projects)
    hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    @contextlib.asynccontextmanager
    async def life(_):
        def adopt():
            try:
                removal.sweep(projects); kho.adopt_all(projects)
            except Exception:
                log.exception("nhận tư liệu cũ vào kho")
        threading.Thread(target=adopt, daemon=True).start()
        yield
        q.close()
    app = FastAPI(title="VF Studio", lifespan=life, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.queue = q

    @app.middleware("http")
    async def only_this_machine(req: Request, nxt):
        """Chặn trang web lạ mượn trình duyệt gọi vào máy chủ này (DNS rebinding, CSRF)."""
        origin = req.headers.get("origin")
        bad = req.headers.get("host") not in hosts or (origin and origin not in {f"http://{h}" for h in hosts})
        if bad or (req.method not in ("GET", "HEAD") and req.headers.get("x-vf") != "1"):
            return JSONResponse({"detail": "Chỉ dùng được từ VF Studio trên máy này"}, 403)
        res = await nxt(req)
        res.headers["X-Content-Type-Options"] = "nosniff"
        res.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'"
        res.headers.setdefault("Cache-Control", "no-cache")
        return res

    for exc, code in ((Conflict, 409), (Locked, 423), (ValueError, 422), (FileNotFoundError, 404), (KeyError, 404), (FFmpegError, 422)):
        def on(_, e, code=code):
            msg = "Không đọc được file âm thanh/video này" if isinstance(e, FFmpegError) else "Không tìm thấy" if code == 404 else str(e)
            return JSONResponse({"detail": msg}, code)
        app.add_exception_handler(exc, on)

    def inside(rel: str) -> Path:
        p = (projects / rel).resolve()
        if not p.is_relative_to(projects) or any(x.startswith(".") for x in p.relative_to(projects).parts):
            raise HTTPException(404, "Không tìm thấy")
        return p

    def store(slug: str) -> Store:
        d = projects / slug
        if not re.fullmatch(r"[^/\\]+", slug) or slug[0] in "._" or d.is_symlink() or not d.is_dir() or not is_project(d):
            raise HTTPException(404, "Không tìm thấy phim")
        return Store(d)

    # ---------- dự án ----------
    @app.get("/api/status")
    def status():
        return {"gpu": gpu(), "jobs": q.list(), "projects": str(projects)}

    @app.get("/api/projects")
    def list_projects():
        rows = []
        for d in sorted((d for d in projects.iterdir() if d.is_dir() and not d.is_symlink() and d.name[0] not in "._"),
                        key=lambda d: -d.stat().st_mtime):
            if not is_project(d) and (k := kind_of(d)):
                try:
                    rows.append({"slug": d.name, "kind": k, **Panel(d).row()})
                except Exception as e:                                   # cấu hình hỏng: vẫn mở ra sửa được
                    rows.append({"slug": d.name, "title": d.name, "kind": k, "trang_thai": str(e)[:200]})
                continue
            if not is_project(d):
                rows.append({"slug": d.name, "title": d.name, "kind": "khac"}); continue
            try:
                v = Store(d).view()
                L = [x for x in v["lines"] if x["tt"] != "goc"]
                rows.append({"slug": d.name, "title": v["title"], "kind": v["kind"], "locked": v["locked"], "total": len(L),
                             "ok": sum(x["tt"] == "dat" for x in L), "low": sum(x["tt"] == "thap" for x in L),
                             "heard": sum(bool(x.get("da_nghe")) for x in L), "seconds": sum(x.get("dai") or 0 for x in L)})
            except Exception as e:                                       # một phim hỏng không làm mất cả danh sách
                rows.append({"slug": d.name, "title": d.name, "kind": "loi", "msg": str(e)[:200]})
        return rows

    @app.post("/api/projects", status_code=201)
    def new_project(b: NewProject):
        base = slugify(b.title) or "phim"; slug, n = base, 2
        while (projects / slug).exists():
            slug, n = f"{base}_{n}", n + 1
        d = projects / slug
        if b.kind in KINDS:
            scaffold.create(b.kind, d, b.title.strip()[:100], b.mau); return {"slug": slug}
        d.mkdir()
        write_json(d / "studio.json", {"ten": b.title.strip(), "loai": b.kind})
        if b.kind == "truyen":
            write_text(d / "input/truyen.txt", b.text)
            write_text(d / "project.yaml", STORY_YAML.format(slug=slug))
        else:
            write_json(d / "loi.json", [])
            write_text(d / "project.yaml", FILM_YAML.format(slug=slug))
            if b.text.strip():
                s = Store(d); s.save_lines(bulk_lines(b.text), s.view()["etag"])
        return {"slug": slug}

    @app.get("/api/p/{slug}")
    def project(slug: str):
        if (d := projects / slug).parent == projects and not d.is_symlink() and slug[0] not in "._" and kind_of(d):
            return {"slug": slug, "title": slug, "kind": kind_of(d), "lines": [], "panel": True}        # chi tiết ở /vf
        return {**store(slug).view(), "busy": sorted(q.busy_ids(slug))}

    @app.put("/api/p/{slug}/lines")
    def put_lines(slug: str, b: Lines):
        return {"etag": store(slug).save_lines(b.lines, b.etag)}

    @app.put("/api/p/{slug}/text")
    def put_text(slug: str, b: Text):
        return {"etag": store(slug).save_text(b.text, b.etag)}

    @app.put("/api/p/{slug}/config")
    def put_config(slug: str, b: Config):
        s, c = store(slug), b.model_dump(exclude_none=True)
        for ref in filter(None, [c.get("voice"), *c.get("roles", {}).values()]):
            lib.resolve(ref)
        if s.kind == "tulieu" and any(c.get("roles", {}).values()):
            raise ValueError("Phim tư liệu chỉ dùng giọng AI cho người dẫn")
        if "pron" in c:
            c["pron"] = {k.strip(): v.strip() for k, v in c["pron"].items() if k.strip() and v.strip()}
        s.save_config(c)
        return s.config()

    # ---------- giọng ----------
    @app.post("/api/p/{slug}/record", status_code=202)
    def record(slug: str, b: Record):
        s = store(slug)
        if s.locked:
            raise Locked("Phim đã chốt, chỉ xem được")
        rows, busy = [x for x in s.view()["lines"] if x["tt"] != "goc"], q.busy_ids(slug)
        want = {"thieu": lambda x: x["tt"] in ("chua", "cu", "giong"), "tat_ca": lambda x: True, "ids": lambda x: x["id"] in b.ids}[b.mode]
        rows = [x for x in rows if want(x) and x["id"] not in busy]
        if not rows:
            raise ValueError("Không có câu nào cần thu")
        cfg = s.config()
        for x in rows:
            ref = s.voice_for(x["role"], cfg)
            if not ref:
                raise ValueError("Hãy chọn giọng đọc trước khi thu")
            lib.resolve(ref)
        return q.add("thu", slug, f"{s.title}: thu {len(rows)} câu", ids=[x["id"] for x in rows])

    @app.get("/api/p/{slug}/takes/{i}")
    def takes(slug: str, i: str):
        return store(slug).takes(i)

    @app.post("/api/p/{slug}/takes/{i}/select")
    def select(slug: str, i: str, b: Take):
        store(slug).select(i, b.n, by_user=True); return {"ok": True}

    @app.post("/api/p/{slug}/takes/{i}/heard")
    def heard(slug: str, i: str, b: Heard):
        store(slug).set_heard(i, b.ok); return {"ok": True}

    # ---------- kho giọng ----------
    @app.get("/api/voices")
    def voices():
        used = lib.used_in(); return [{**v, "dung": used.get(v["ref"], [])} for v in lib.list()]

    @app.delete("/api/voices/{ref}")
    def delete_voice(ref: str):
        films, jobs = lib.used_in().get(ref, []), q.list()
        if any(j["status"] in ("cho", "chay") and (j.get("voice") == ref or j["project"] in films) for j in jobs):
            raise Conflict("Giọng này đang được dùng trong hàng đợi. Hãy chờ xong hoặc dừng việc đó rồi xoá")
        lib.remove(ref)
        for j in jobs:                                                   # bản nghe thử cũng mang giọng này
            if j["kind"] == "nghe_thu" and j.get("voice") == ref:
                (projects / j["out"]).unlink(missing_ok=True)
        return {"ok": True}

    @app.post("/api/voices/source", status_code=201)
    def upload(file: UploadFile = File(...)):
        p = save_upload(file, projects / "_giong" / "_nguon", SOUND)
        try:
            if not has_audio(p):
                raise ValueError("File này không có tiếng")
            return {"source": str(p.relative_to(projects)), "seconds": duration(p)}
        except Exception:
            p.unlink(missing_ok=True); raise

    @app.post("/api/voices", status_code=201)
    def add_voice(b: NewVoice):
        src = inside(b.source)
        if not src.is_file() or src.suffix.lower() not in MEDIA:
            raise HTTPException(404, "Không tìm thấy file nguồn")
        return lib.add(src, b.start, b.end, b.name, b.owner, b.consent)

    @app.post("/api/voices/try", status_code=202)
    def try_voice(b: Try):
        lib.resolve(b.voice)
        out = f"_giong/_thu/{uuid.uuid4().hex[:10]}.wav"
        return q.add("nghe_thu", "", "Nghe thử giọng", voice=b.voice, text=b.text, out=out)

    app.include_router(story_router(store, q, save_upload, lib))
    app.include_router(edit_router(projects, store, q))
    app.include_router(footage_router(projects, store, q, save_upload))
    app.include_router(panel_router(projects, q, save_upload))
    app.include_router(kho_router(projects, store))

    # ---------- hàng đợi ----------
    @app.post("/api/jobs/{jid}/stop")
    def stop(jid: str):
        q.stop(jid); return {"ok": True}

    @app.post("/api/jobs/{jid}/move")
    def move(jid: str, b: Move):
        q.move(jid, b.delta); return {"ok": True}

    # ---------- file ----------
    @app.get("/media/{rel:path}")
    def media(rel: str):
        p = inside(rel)
        if not p.is_file() or p.suffix.lower() not in MEDIA:
            raise HTTPException(404, "Không tìm thấy")
        return FileResponse(p)

    app.mount("/fonts", StaticFiles(directory=FONTS), name="fonts")
    app.mount("/", StaticFiles(directory=STATIC, html=True), name="static")
    return app
