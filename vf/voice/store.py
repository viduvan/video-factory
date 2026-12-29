"""Một phim trong projects/: danh sách câu, các lượt thu, lượt đang dùng, cấu hình giọng.

Phim tư liệu đọc loi.json. Truyện đọc văn bản trong project.yaml rồi gán mã câu cố định, lưu ở cau.json.
giong/cau/<id>.wav|json là lượt đang dùng (định dạng của thu_loi.py); giong/luot/<id>/<n>.* giữ mọi lượt.
"""
from __future__ import annotations
import difflib, re, shutil, time, uuid
from pathlib import Path
from .. import config as C
from ..core import kho
from ..story import ingest
from . import files as F

PASS = 0.85
SAFE_ID = re.compile(r"^[\w-]{1,40}$")
EXTRA = ("id", "vai", "vai_nguon")          # phần của cau.json không suy ra được từ văn bản
DEFAULT_CFG = {"voice": "", "roles": {}, "pron": {}, "toc_do": 1.0}     # toc_do: nhân thêm vào nhịp của kiểu truyện hoặc phim, áp dụng khi xuất


class Locked(RuntimeError):
    """Phim đã chốt: chỉ xem."""


def is_project(d: Path) -> bool:
    return (d / "loi.json").exists() or _story_yaml(d)


def _story_yaml(d: Path) -> bool:
    y = d / "project.yaml"
    return y.exists() and bool(re.search(r"^type:\s*story\b", y.read_text(encoding="utf-8"), re.M))


class Store:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.info = F.read_json(self.root / "studio.json", {})
        if (self.root / "loi.json").exists():
            self.kind = "tulieu"
            y = self.root / "project.yaml"
            if y.exists() and re.search(r"^type:\s*footage\b", y.read_text(encoding="utf-8"), re.M):
                self.proj = C.load(y)
            else:                                            # phim làm bằng script riêng, chưa có cấu hình
                self.proj = C.Project(name=self.root.name, type="footage", brand={"watermark_text": ["ChimSe", "@kentv2194"]}); self.proj.root = self.root
        elif _story_yaml(self.root):
            self.kind = "truyen"
            self.proj = C.load(self.root / "project.yaml")
        else:
            raise FileNotFoundError(f"{self.root.name} chưa có loi.json hoặc project.yaml kiểu story")
        self.locked = bool(self.info.get("chot", any(self.root.glob("*ban_chot*.mp4"))))

    # ---------- chung ----------
    @property
    def title(self) -> str:
        return self.info.get("ten") or self.root.name

    @property
    def text_path(self) -> Path:
        return self.root / "loi.json" if self.kind == "tulieu" else self.proj.p(self.proj.story.source)

    def _writable(self):
        if self.locked:
            raise Locked("Phim đã chốt, chỉ xem được")

    def config(self) -> dict:
        cfg = {**DEFAULT_CFG, **F.read_json(self.root / "giong/cau_hinh.json", {})}
        if self.kind == "truyen":
            cfg["pron"] = {**self.proj.story.pron, **cfg["pron"]}
        return cfg

    def save_config(self, cfg: dict) -> None:
        self._writable()
        with F.lock(self.root):
            cur = {**DEFAULT_CFG, **F.read_json(self.root / "giong/cau_hinh.json", {})}
            F.write_json(self.root / "giong/cau_hinh.json", {**cur, **{k: v for k, v in cfg.items() if k in DEFAULT_CFG}},
                         backup_in=self.root)

    def speed(self, cfg: dict | None = None) -> float:
        """Tốc độ thật của giọng so với lúc thu. Phim tư liệu còn nhân thêm nhịp trong phim.json khi dựng."""
        v = float((cfg or self.config())["toc_do"])
        return round(v * self.proj.tts.narrator.speed, 4) if self.kind == "truyen" else v

    # ---------- câu ----------
    def lines(self) -> list[dict]:
        """[{id, ch, t, role, title?, goc?}]; câu "goc" là tiếng gốc của phim, không thu."""
        if self.kind == "truyen":
            return [{**r, "role": r.get("vai") or r["role"], "the": r["role"] != "narrator"} for r in self._story_lines()]
        out = []
        for x in F.read_json(self.root / "loi.json", []):
            ch = x.get("ch")
            if ch is None:                                   # loi.json của HCM202: chữ số đầu của mã là chương
                ch = int(x["id"][0]) if x["id"][:1].isdigit() else 0
            out.append({**x, "ch": ch, "t": x.get("t", ""), "role": "narrator"})
        return out

    def chapters(self, lines: list[dict]) -> dict[int, str]:
        names = {int(k): v for k, v in self.info.get("chuong", {}).items()}
        for x in lines:
            if x.get("title"):
                names.setdefault(x["ch"], x["t"])
        return {c: names.get(c, "Mở đầu" if c == 0 else f"Chương {c}") for c in dict.fromkeys(x["ch"] for x in lines)}

    def _ingest(self):
        sc = self.proj.story
        text = ingest.normalize(ingest.read_text(self.text_path))
        raw, _ = ingest.to_lines(ingest.split_chapters(text, sc.chapter_regex), sc.chunk_chars, self.proj.audio)
        return raw

    def pauses(self) -> list[float]:
        """Giây nghỉ sau mỗi câu của lines(), theo kiểu truyện đang chọn."""
        return [l.pause_after for l in self._ingest()]

    def _story_lines(self) -> list[dict]:
        raw = self._ingest()
        new = [{"ch": l.meta["chapter"], "t": l.text, "role": l.role, **({"title": True} if l.meta.get("title") else {})} for l in raw]
        path = self.root / "cau.json"
        strip = lambda rows: [{k: v for k, v in r.items() if k not in EXTRA} for r in rows]
        old = F.read_json(path, [])
        if strip(old) == new:
            return old
        if self.locked:
            return _keep_ids(old, new)
        with F.lock(self.root):
            old = F.read_json(path, [])
            rows = old if strip(old) == new else _keep_ids(old, new)
            if rows is not old:
                F.write_json(path, rows, backup_in=self.root)
        return rows

    def set_roles(self, roles: dict[str, str], by_user: bool) -> int:
        """Gán vai cho câu. Thẻ [Vai] trong văn bản luôn thắng; máy đoán không đè vai người dùng đã chọn."""
        self._writable(); self._story_lines()
        n = 0
        with F.lock(self.root):
            path = self.root / "cau.json"; rows = F.read_json(path, [])
            for r in rows:
                v = roles.get(r["id"], "").strip()[:30]
                if not v or r["role"] != "narrator" or (not by_user and r.get("vai_nguon") == "nguoi"):
                    continue
                r.update(vai=v, vai_nguon="nguoi" if by_user else "may"); n += 1
            F.write_json(path, rows, backup_in=self.root)
        return n

    def save_lines(self, lines: list[dict], etag: str) -> str:
        """Thay toàn bộ loi.json; câu mới (chưa có id) được cấp mã chưa từng dùng."""
        self._writable()
        if self.kind != "tulieu":
            raise ValueError("Truyện được sửa bằng văn bản, không sửa từng dòng")
        with F.lock(self.root):
            before = {x["id"]: x for x in F.read_json(self.root / "loi.json", [])}
            used = set(before) | {p.name for p in (self.root / "giong/luot").glob("*")} | {p.stem for p in (self.root / "giong/cau").glob("*.json")}
            out, seen = [], set()
            for x in lines:
                i, ch = x.get("id") or "", int(x.get("ch", 0))
                if i and not SAFE_ID.match(i) or i in seen:
                    raise ValueError(f"Mã câu không hợp lệ hoặc bị trùng: {i!r}")
                if not i:
                    n = 0
                    while (i := f"{ch:02d}{n:02d}") in used:
                        n += 1
                used.add(i); seen.add(i)
                row = {**before.get(i, {}), "id": i, "t": str(x.get("t", "")).strip()}
                if "ch" in row or i not in before or ch != int(i[0] if i[0].isdigit() else 0):
                    row["ch"] = ch
                goc = x.get("goc")
                row.pop("goc", None)
                if goc:
                    row["goc"] = goc
                if not row["t"]:
                    if not goc:
                        raise ValueError(f"Câu {i} đang trống")
                    row.pop("t")
                out.append(row)
            return F.write_json(self.root / "loi.json", out, etag, self.root)

    def save_text(self, text: str, etag: str) -> str:
        self._writable()
        if self.kind != "truyen":
            raise ValueError("Phim tư liệu được sửa theo từng câu")
        if self.text_path.suffix.lower() == ".docx":
            raise ValueError("Truyện này đọc từ file Word. Hãy sửa trong Word")
        with F.lock(self.root):
            tag = F.write_text(self.text_path, text, etag, self.root)
        self.lines()
        return tag

    # ---------- lượt thu ----------
    def _cau(self, i: str, ext: str) -> Path:
        if not SAFE_ID.match(i):
            raise ValueError("Mã câu không hợp lệ")
        return self.root / "giong/cau" / f"{i}.{ext}"

    def _luot(self, i: str) -> Path:
        self._cau(i, "wav")
        return self.root / "giong/luot" / i

    def _state(self) -> dict:
        return F.read_json(self.root / "giong/trang_thai.json", {})

    def _set_state(self, i: str, **kw) -> None:
        st = self._state(); st[i] = {**st.get(i, {}), **kw}
        F.write_json(self.root / "giong/trang_thai.json", st)

    def _next(self, i: str) -> str:
        return f"{max([int(p.stem) for p in self._luot(i).glob('*.json') if p.stem.isdigit()], default=0) + 1:03d}"

    def _archive_current(self, i: str) -> None:
        """Lượt do script cũ thu chỉ nằm ở giong/cau: chép vào giong/luot trước khi có gì thay nó."""
        w, j = self._cau(i, "wav"), self._cau(i, "json")
        if not w.exists() or not j.exists():
            return
        cur = self._state().get(i, {}).get("luot")
        kept = self._luot(i) / f"{cur}.wav"
        if cur and kept.exists() and F.etag(kept) == F.etag(w):
            return
        n = self._next(i)
        F.copy(w, self._luot(i) / f"{n}.wav")
        F.write_json(self._luot(i) / f"{n}.json", {**F.read_json(j), "nguon": "script cũ"})
        self._set_state(i, luot=n)

    def takes(self, i: str) -> list[dict]:
        cur = self._state().get(i, {}).get("luot")
        rows = [{**F.read_json(p), "n": p.stem, "chon": p.stem == cur, "wav": str(p.with_suffix(".wav").relative_to(self.root))}
                for p in sorted(self._luot(i).glob("*.json"))]
        if not cur and self._cau(i, "json").exists():
            rows.insert(0, {**F.read_json(self._cau(i, "json")), "n": "", "chon": True, "wav": f"giong/cau/{i}.wav"})
        return [{k: v for k, v in r.items() if k != "tu"} for r in rows]

    def add_take(self, line: dict, wav: Path, info: dict) -> str:
        """Lưu một lượt mới; không đụng lượt đang dùng."""
        self._writable()
        with F.lock(self.root):
            self._archive_current(line["id"])
            n = self._next(line["id"]); d = self._luot(line["id"])
            F.copy(wav, d / f"{n}.wav")                      # json ghi sau cùng: có json nghĩa là lượt đã trọn vẹn
            F.write_json(d / f"{n}.json", {"id": line["id"], "t": line["t"], **info, "luc": time.strftime("%Y-%m-%d %H:%M:%S")})
        kho.of(self.root).note("giong", d / f"{n}.wav", line["t"], giay=info.get("dai"), diem=info.get("diem"), giong=info.get("giong"), cau=line["id"], luot=n)
        return n

    def select(self, i: str, n: str, by_user: bool) -> None:
        self._writable()
        src = self._luot(i) / f"{n}.json"
        if not re.fullmatch(r"\d{3,}", n) or not src.exists():
            raise ValueError(f"Câu {i} không có lượt {n}")
        with F.lock(self.root):
            self._archive_current(i)
            j = F.read_json(src)
            F.copy(src.with_suffix(".wav"), self._cau(i, "wav"))
            F.write_json(self._cau(i, "json"), {k: j[k] for k in ("id", "t", "diem", "nghe", "tu", "dai", "toc", "giong") if k in j})
            self._set_state(i, luot=n, nguoi_chon=by_user, nghe=False)

    def set_heard(self, i: str, ok: bool) -> None:
        self._writable()
        if not self._cau(i, "json").exists():
            raise ValueError("Câu này chưa thu")
        with F.lock(self.root):
            self._set_state(i, nghe=ok)

    def keep_current(self, line: dict) -> bool:
        """Đúng khi người dùng đã chọn hoặc xác nhận lượt đang dùng, lời và giọng chưa đổi."""
        s, j = self._state().get(line["id"], {}), F.read_json(self._cau(line["id"], "json"))
        return bool(j and j["t"] == line["t"] and not self.other_voice(line, j) and (s.get("nguoi_chon") or s.get("nghe")))

    def voice_for(self, role: str, cfg: dict | None = None) -> str:
        """Phim tư liệu chỉ có một giọng người dẫn; truyện có giọng theo vai, thiếu thì dùng giọng người dẫn."""
        cfg = cfg or self.config()
        return (cfg["roles"].get(role) if self.kind == "truyen" else "") or cfg["voice"]

    def other_voice(self, line: dict, j: dict, cfg: dict | None = None) -> bool:
        want = self.voice_for(line["role"], cfg)
        return bool(want and j.get("giong") and j["giong"] != want)

    def current(self, i: str) -> dict | None:
        return F.read_json(self._cau(i, "json"))

    def rename(self, name: str) -> None:
        self._writable(); self.info = {**self.info, "ten": name}
        F.write_json(self.root / "studio.json", self.info, backup_in=self.root)

    def purge(self, ids: set[str]) -> None:
        """Bỏ hẳn các câu đã xoá: mọi lượt thu, trạng thái và dòng của chúng trong kho."""
        self._writable()
        if not ids:
            return
        with F.lock(self.root):
            for i in ids:
                shutil.rmtree(self._luot(i), ignore_errors=True)
                for ext in ("wav", "json"):
                    self._cau(i, ext).unlink(missing_ok=True)
            F.write_json(self.root / "giong/trang_thai.json", {k: v for k, v in self._state().items() if k not in ids})
        kho.of(self.root).forget(*(self._luot(i) for i in ids))

    # ---------- cho giao diện ----------
    def view(self) -> dict:
        st, rows, cfg = self._state(), [], self.config(); toc = self.speed(cfg)
        lines = self.lines()
        for x in lines:
            j, s = self.current(x["id"]), st.get(x["id"], {})
            r = {k: x[k] for k in ("id", "ch", "t", "role", "title", "goc", "bh", "the", "vai_nguon") if k in x}
            if x.get("goc"):
                r["tt"] = "goc"
            elif not j:
                r["tt"] = "chua"
            else:
                r["tt"] = "cu" if j["t"] != x["t"] else "thap" if j.get("diem", 0) < PASS else "dat"
                if r["tt"] != "cu" and self.other_voice(x, j, cfg):
                    r["tt"] = "giong"
                r.update(diem=j.get("diem"), nghe_ra=j.get("nghe"), dai=j["dai"] / toc if j.get("dai") else j.get("dai"), da_nghe=bool(s.get("nghe")) and r["tt"] not in ("cu", "giong"),
                         nguoi_chon=bool(s.get("nguoi_chon")), luot=s.get("luot", ""),
                         wav=f"giong/cau/{x['id']}.wav", v=int(self._cau(x["id"], "wav").stat().st_mtime))
            rows.append(r)
        return {"slug": self.root.name, "title": self.title, "kind": self.kind, "locked": self.locked, "lines": rows,
                "chapters": self.chapters(lines), "roles": list(dict.fromkeys(x["role"] for x in lines)) or ["narrator"],
                "config": cfg, "toc": toc, "etag": F.etag(self.text_path),
                **({"text": ingest.read_text(self.text_path), "chi_doc": self.text_path.suffix.lower() == ".docx"} if self.kind == "truyen" else {})}


def _keep_ids(old: list[dict], new: list[dict]) -> list[dict]:
    """Giữ mã câu khi chèn/xoá/sửa đoạn: đoạn không đổi giữ mã, đoạn dời chỗ mang mã theo, đoạn sửa nhận lại mã của đoạn nó thay."""
    ids: list[dict | None] = [None] * len(new)
    key = lambda r: (r["role"], r["t"])
    ops = difflib.SequenceMatcher(None, [key(r) for r in old], [key(r) for r in new], autojunk=False).get_opcodes()
    left = {a for op, a1, a2, _, _ in ops if op != "equal" for a in range(a1, a2)}; spot: dict[tuple, list[int]] = {}
    take = lambda a, b: ids.__setitem__(b, {k: old[a][k] for k in EXTRA if k in old[a]})
    for a in sorted(left):
        spot.setdefault(key(old[a]), []).append(a)
    for op, a1, a2, b1, b2 in ops:
        for b in range(b1, b2):
            if op == "equal":
                take(a1 + b - b1, b)
            elif L := spot.get(key(new[b])):
                a = L.pop(0); left.discard(a); take(a, b)
    for op, a1, a2, b1, b2 in ops:
        if op == "replace":
            for a, b in zip(range(a1, a2), range(b1, b2)):
                if ids[b] is None and a in left:
                    take(a, b)
    return [{**(i or {"id": "c" + uuid.uuid4().hex[:8]}), **r} for i, r in zip(ids, new)]
