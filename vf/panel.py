"""Bảng điều khiển cho dự án docu, motion, puppet: đọc trạng thái, sửa cấu hình và nội dung, nhập giọng, duyệt.
Dựng phim vẫn do các lệnh `vf` làm; ở đây chỉ đọc và ghi file của dự án."""
from __future__ import annotations
import bisect, json, re, shutil
from pathlib import Path
import yaml
from pydantic import ValidationError
from . import config, release
from .core.gen import MOOD_PROMPTS
from .core.tts import available
from .core.tts.providers.inbox import EXTS, receive, requests
from .core.yamlset import update
from .motion import STYLES_DIR
from .voice import files as F

KINDS = ("docu", "motion", "puppet")
VIDEO = {".mp4", ".mov", ".webm", ".mkv"}
LABEL = {"project.yaml": "Cấu hình đầy đủ", "scenes.json": "Kịch bản phân cảnh", "motion.json": "Kịch bản cảnh", "story.json": "Bảng cảnh", "script.txt": "Lời đọc", "sources.md": "Nguồn dữ kiện", "notes.md": "Tài liệu nguồn"}


def _chain(v: str) -> str:
    v = ",".join(x.strip() for x in str(v).split(",") if x.strip()); bad = [x for x in v.split(",") if x not in available()]
    if not v or bad:
        raise ValueError(f"Không có máy đọc: {', '.join(bad) or '(trống)'}")
    return v


def _num(a, b, whole=False):
    def f(v):
        try:
            x = float(str(v).replace(",", "."))
        except ValueError:
            raise ValueError("Hãy nhập một số") from None
        if not a <= x <= b:
            raise ValueError(f"Số phải từ {a:g} đến {b:g}")
        return int(x) if whole else x
    return f


def _one(*L):
    def f(v):
        if v not in L:
            raise ValueError("Giá trị không hợp lệ")
        return v
    return f


_text = lambda n: lambda v: str(v).strip()[:n]                                     # noqa: E731
_styles = lambda: sorted(p.stem for p in STYLES_DIR.glob("*.css"))                 # noqa: E731
# Mục sửa được bằng ô nhập → (loại dự án, hàm kiểm). Các mục khác sửa trong project.yaml.
FIELDS = {"publish.title": (KINDS, _text(100)), "tts.narrator.provider": (KINDS, _chain), "tts.narrator.voice": (KINDS, _text(300)), "tts.narrator.style": (KINDS, _text(400)),
          "tts.narrator.speed": (KINDS, _num(.5, 2)), "music.enabled": (KINDS, bool), "music.gain_db": (KINDS, _num(-40, 0)),
          "music.generator": (("motion", "puppet"), _one("pool", "stableaudio", "acestep", "dummy")), "music.mood": (("motion", "puppet"), _one(*MOOD_PROMPTS)),
          "docu.topic": (("docu",), _text(200)), "docu.target_scenes": (("docu",), _num(1, 80, True)), "motion.style": (("motion",), lambda v: _one(*_styles())(v)),
          "motion.watermark": (("motion",), bool), "puppet.res": (("puppet",), lambda v: _one(720, 1080)(int(v)))}


def kind_of(d: Path) -> str | None:
    y = d / "project.yaml"
    m = re.search(r"^type:\s*(\w+)", y.read_text(encoding="utf-8"), re.M) if y.is_file() else None
    return m[1] if m and m[1] in KINDS else None


class Panel:
    def __init__(self, root: Path):
        self.root = Path(root); self.kind = kind_of(self.root); self.yaml = self.root / "project.yaml"
        if not self.kind:
            raise FileNotFoundError(root)

    @property
    def proj(self) -> config.Project:
        try:
            return config.load(self.yaml)
        except (yaml.YAMLError, ValidationError) as e:
            raise ValueError("project.yaml: " + _why(e)) from None

    @property
    def out(self) -> Path:
        return self.proj.p(self.proj.out_dir)

    # ---------- cấu hình và nội dung ----------
    def files(self) -> dict[str, Path]:
        """Tên → file nội dung của dự án; chỉ những file này sửa được từ giao diện."""
        p = self.proj
        if self.kind == "docu":
            L = [p.docu.scenes, *p.docu.sources]
        elif self.kind == "motion":
            L = [p.motion.script, "sources.md"]
        else:
            L = [p.puppet.script, p.puppet.story, p.puppet.sources]
        ok = {str(x): (self.root / x) for x in [*L, "project.yaml"]}
        return {k: f for k, f in ok.items() if f.resolve().is_relative_to(self.root.resolve()) and f.suffix in (".json", ".md", ".txt", ".yaml")}

    def save(self, changes: dict, etag: str) -> str:
        """Đổi vài mục cấu hình, giữ ghi chú trong file."""
        ok = {}
        for k, v in changes.items():
            kinds, check = FIELDS.get(k, ((), None))
            if self.kind not in kinds:
                raise ValueError(f"Không sửa được mục {k} ở đây")
            ok[k] = check(v)
        text = update(self.yaml.read_text(encoding="utf-8"), ok); self._check("project.yaml", text)
        with F.lock(self.root):
            return F.write_text(self.yaml, text, etag, self.root)

    def read(self, name: str) -> dict:
        f = {"project.yaml": self.yaml}.get(name) or self.files()[name]                      # cấu hình hỏng vẫn mở ra sửa được
        return {"ten": name, "chu": f.read_text(encoding="utf-8") if f.exists() else "", "etag": F.etag(f)}

    def write(self, name: str, text: str, etag: str) -> str:
        f = {"project.yaml": self.yaml}.get(name) or self.files()[name]; self._check(name, text)
        with F.lock(self.root):
            return F.write_text(f, text, etag, self.root)

    def _check(self, name: str, text: str) -> None:
        try:
            if name == "project.yaml":
                d = yaml.safe_load(text)
                if not isinstance(d, dict) or d.get("type") != self.kind:
                    raise ValueError(f"phải giữ dòng type: {self.kind}")
                p = config.Project.model_validate(d)
                if getattr(p, self.kind) is None:
                    raise ValueError(f"thiếu nhóm {self.kind}:")
            elif name.endswith(".json"):
                d = json.loads(text)
                if self.kind == "docu":
                    from .docu.schema import Script
                    s = Script.model_validate(d); ids = [x.id for x in s.scenes]
                    if len(set(ids)) < len(ids) or not all(re.fullmatch(r"[\w-]{1,40}", i) for i in ids):
                        raise ValueError("mã cảnh (id) phải khác nhau, chỉ gồm chữ, số, gạch")
                elif self.kind == "motion":
                    from .motion.schema import MotionScript
                    MotionScript.model_validate(d)
                elif not isinstance(d, dict) or not isinstance(d.get("shots"), list):
                    raise ValueError("cần có danh sách shots")
        except (yaml.YAMLError, ValidationError, ValueError) as e:
            raise ValueError(f"{name}: {_why(e)}") from None

    # ---------- xem ----------
    def row(self) -> dict:
        """Một dòng trong danh sách dự án."""
        v = release.versions(self.root); p = self.pending()
        return {"title": self.proj.publish.title or self.root.name, "trang_thai": f"Chờ duyệt: {p['ten']}" if p else f"Đã dựng bản v{v[0]['n']}" if v else "Đã dựng" if self.film() else "Chưa dựng"}

    def film(self) -> Path | None:
        p = self.proj; return next((f for n in (f"{p.name}_vi.mp4", f"{p.name}.mp4", f"{p.name}_nosub.mp4") if (f := self.out / n).exists()), None)

    def rel(self, f: Path) -> str:
        return str(f.resolve().relative_to(self.root.resolve()))

    def view(self) -> dict:
        base = {"slug": self.root.name, "kind": self.kind, "title": self.root.name, "etag": F.etag(self.yaml), "versions": release.versions(self.root)}
        try:
            p = self.proj
        except ValueError as e:
            return {**base, "loi": str(e), "tep": [{"ten": "project.yaml", "nhan": LABEL["project.yaml"]}]}
        d = p.model_dump(); get = lambda k: _dig(d, k)
        return {**base, "title": p.publish.title or p.name, "cau_hinh": {k: get(k) for k, (kinds, _) in FIELDS.items() if self.kind in kinds}, "kieu": _styles(), "may": available(),
                "tep": [{"ten": k, "nhan": LABEL.get(Path(k).name, k), "co": f.exists() and f.stat().st_size > 0} for k, f in self.files().items()],
                "canh": self._scenes(), "anh": self._stills(), "kiem": F.read_json(self.out / "kiem_tra.json"), "giong": self._requests(), "buoc": self.steps(), "cho": self.pending(),
                "review": self._review(), "phim": self.rel(f) if (f := self.film()) else "", "dang": self._publish(), "nhap": any(x in ("aistudio", "inbox") for x in p.tts.narrator.provider.split(","))}

    def _scenes(self) -> list[dict]:
        try:
            if self.kind == "docu":
                from .docu.schema import Script
                s = Script.model_validate_json(self.proj.p(self.proj.docu.scenes).read_text(encoding="utf-8")); out = []
                for x in s.scenes:
                    f = self.clip(x)
                    out.append({"id": x.id, "loai": x.mood, "loi": [n.text for n in x.narration] + [f"{n.role}: {n.text}" for n in x.dialog], "chu": [n.text for n in x.onscreen], "prompt": s.prompt_for(x),
                                "clip": self.rel(f) if f.exists() and f.resolve().is_relative_to(self.root.resolve()) else "", "co": f.exists(), "v": int(f.stat().st_mtime) if f.exists() else 0})
                return out
            if self.kind == "motion":
                from .motion.schema import MotionScript
                s = MotionScript.model_validate_json(self.proj.p(self.proj.motion.script).read_text(encoding="utf-8"))
                return [{"id": f"m{i:02d}", "loai": x.type, "loi": [x.narration]} for i, x in enumerate(s.scenes)]
        except (FileNotFoundError, ValidationError):
            pass
        return []

    def clip(self, sc) -> Path:
        d = self.proj.p(self.proj.docu.clips_dir); return (d.parent / sc.clip) if sc.clip else d / f"{sc.id}.mp4"

    def _stills(self) -> list[dict]:
        if self.kind == "puppet":
            L = sorted((self.out / "_draft/work").glob("sheet_*.jpg"), key=lambda f: int(re.sub(r"\D", "", f.stem) or 0)); return [{"file": self.rel(f), "v": f.stat().st_mtime_ns // 10 ** 6} for f in L]
        L = sorted((self.out / "stills").glob("still_*.jpg")); st = (F.read_json(self.out / "timeline.json") or {}).get("starts") or [0]
        return [{"file": self.rel(f), "v": f.stat().st_mtime_ns // 10 ** 6, "canh": max(0, bisect.bisect_right(st, float(f.stem[6:])) - 1)} for f in L]

    def _requests(self) -> list[dict]:
        L = requests(self.root / "tts_inbox"); return [{"id": r["id"], "chu": r["text"], "giong": r["voice"], "kieu": r["style"], "file": f"tts_inbox/{r['file']}" if r["file"] else ""} for r in L]

    def _publish(self) -> dict | None:
        m = F.read_json(self.out / "youtube_metadata.json"); t = self.out / "youtube_description.txt"
        return {"title": m.get("title", ""), "tags": ", ".join(m.get("tags", [])), "description": m.get("description") or (t.read_text(encoding="utf-8") if t.exists() else "")} if m else None

    def _review(self) -> dict | None:
        """Số đo của gói review, so với tiêu chuẩn kênh."""
        f = self.out / "review/review.json"; r = F.read_json(f)
        if not r:
            return None
        n = lambda x: "không đo được" if x is None else f"{x:.1f}".replace(".", ","); video = []
        for name, v in r["videos"].items():
            if name == "video_noaudio.mp4":                                                    # bản trung gian trong gói review cũ
                continue
            I, tp = v["loudness"]["integrated_lufs"], v["loudness"]["true_peak_dbfs"]; long = [(a, b) for a, b in v["silences_over_1_5s"] if b - a > 3]; hush = max((b - a for a, b in v["silences_over_1_5s"]), default=0)
            video.append({"ten": name, "giay": v["seconds"], "to": [self.rel(self.out / "review" / Path(s).name) for s in v["sheets"]], "do": [
                {"ten": "Độ to", "ok": I is not None and abs(I + 16) <= 1.5, "gia_tri": n(I) + " LUFS", "can": "-16 ± 1,5"}, {"ten": "Đỉnh âm thanh", "ok": tp is not None and tp <= -1, "gia_tri": n(tp) + " dBFS", "can": "≤ -1"},
                {"ten": "Khoảng lặng dài nhất", "ok": not long, "gia_tri": n(hush) + " giây" if hush else "dưới 1,5 giây", "can": "≤ 3 giây", "cho": [[a, f"lặng {n(b - a)} giây"] for a, b in long]}]})
        a = r.get("asr_vs_script") or {}; film = self.film()
        return {"v": f.stat().st_mtime_ns // 10 ** 6, "cu": bool(film and film.stat().st_mtime > f.stat().st_mtime), "video": video, "khop": a.get("similarity"), "nghe": a.get("skipped", ""),
                "lam_lai": [{"buoc": x["task"], "ly_do": x.get("reasons") or []} for x in r.get("rework", [])]}

    # ---------- docu: các bước của đội agent và cổng duyệt ----------
    def steps(self) -> list[dict]:
        if self.kind != "docu":
            return []
        from .agents.teams import docu_plan
        st = F.read_json(self.out / "run_state.json") or {}; T, R = st.get("tasks", {}), st.get("reports", {})
        return [{"id": t.id, "ten": t.brief, "tt": T.get(t.id, {}).get("status", "pending") if T else "chua", "lan": T.get(t.id, {}).get("attempt", 0), "ghi": R.get(t.id, {}).get("notes", "") if T.get(t.id, {}).get("status") == "waiting_human" else "",
                 "sua": T.get(t.id, {}).get("feedback", [])[-1:]} for t in docu_plan(self.proj)]

    def pending(self) -> dict | None:
        """Bản đang chờ người dùng duyệt, kèm thứ cần xem."""
        p = F.read_json(self.out / "pending_approval.json")
        if self.kind != "docu" or not p or (F.read_json(self.out / "run_state.json") or {}).get("tasks", {}).get(p["task"], {}).get("status") != "waiting_human":
            return None
        from .agents.teams import docu_plan
        from .agents.runner import _hash_artifacts
        a = p["artifacts"]; seen = F.read_json(self.out / "approvals.json", {}).get(p["task"], {})
        if seen.get("hash") == p["hash"]:                                                      # đã quyết, chờ chạy tiếp
            return None
        same = _hash_artifacts(type("R", (), {"artifacts": a})) == p["hash"]
        return {"buoc": p["task"], "ten": next((t.brief for t in docu_plan(self.proj) if t.id == p["task"]), p["task"]), "can": p["check"], "hash": p["hash"], "cu": not same,
                "du_kien": F.read_json(Path(a["factsheet"]), []) if "factsheet" in a else None, "phim": self.rel(Path(a["video"])) if a.get("video") and Path(a["video"]).exists() else ""}

    def decide(self, ok: bool, note: str, h: str) -> str:
        p = self.pending(); note = note.strip()
        if not p or p["hash"] != h:
            raise F.Conflict("Bản chờ duyệt đã đổi, hãy tải lại trang")
        if p["cu"] and ok:
            raise ValueError("Nội dung đã bị sửa sau khi đội agent trình duyệt. Hãy chạy lại rồi duyệt")
        if not ok and len(note) < 5:
            raise ValueError("Hãy ghi rõ cần sửa gì: chỗ nào, lỗi gì, sửa thế nào")
        from .agents.runner import decide
        return decide(self.yaml, ok, note)

    # ---------- nhận file ----------
    def take_voice(self, name: str, src: Path) -> str:
        """Gắn file âm thanh vào câu có mã trùng tên file, ví dụ m03.wav hoặc QTKS_m03.wav."""
        stem = Path(name).stem; ids = [r["id"] for r in requests(self.root / "tts_inbox")]
        got = next((i for i in sorted(ids, key=len, reverse=True) if stem == i or re.search(rf"(^|[\W_]){re.escape(i)}$", stem)), None)
        if got is None:
            raise ValueError(f"{name}: tên file không khớp mã câu nào ({', '.join(ids[:4])}…)" if ids else "Chưa có câu nào cần giọng. Hãy bấm Dựng phim trước")
        if src.suffix.lower() not in EXTS:
            raise ValueError(f"Chỉ nhận file {', '.join(EXTS)}")
        receive(self.root / "tts_inbox", got, src); return got

    def take_clip(self, sid: str, src: Path) -> str:
        """Đặt clip cho một cảnh docu; clip cũ được giữ trong clips/_cu."""
        from .docu.schema import Script
        s = Script.model_validate_json(self.proj.p(self.proj.docu.scenes).read_text(encoding="utf-8")); x = next((x for x in s.scenes if x.id == sid), None)
        if self.kind != "docu" or x is None:
            raise ValueError("Không có cảnh này trong kịch bản")
        f = self.clip(x)
        if not f.resolve().is_relative_to(self.root.resolve()):
            raise ValueError("Cảnh này dùng clip ở ngoài thư mục dự án, hãy sửa trong kịch bản")
        f.parent.mkdir(parents=True, exist_ok=True)
        if f.exists():
            old = f.parent / "_cu"; old.mkdir(exist_ok=True); f.replace(old / f"{f.stem}_{f.stat().st_mtime_ns}{f.suffix}")
        shutil.move(src, f); return self.rel(f)


def _dig(d: dict, k: str):
    for p in k.split("."):
        d = d[p]
    return d


def _why(e: Exception) -> str:
    """Lỗi đầu tiên, kèm vị trí, đủ để người dùng sửa."""
    if isinstance(e, ValidationError):
        x = e.errors()[0]; return f"mục {'.'.join(str(p) for p in x['loc']) or '(gốc)'}: {x['msg']}" + (f" (và {e.error_count() - 1} lỗi nữa)" if e.error_count() > 1 else "")
    if isinstance(e, json.JSONDecodeError):
        return f"sai cú pháp JSON ở dòng {e.lineno}, cột {e.colno}: {e.msg}"
    m = getattr(e, "problem_mark", None)
    return f"sai cú pháp YAML ở dòng {m.line + 1}, cột {m.column + 1}: {getattr(e, 'problem', '')}" if m else str(e)[:300]
