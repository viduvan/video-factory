"""Xem và sửa phim.json cho giao diện: chỉ nhận phần thay đổi, kiểm từng ô, giữ nguyên những gì không hiểu."""
from __future__ import annotations
import re, subprocess
from pathlib import Path
from .. import release
from ..core.kho import key
from ..core.ffmpeg import FFmpegError
from ..motion import STYLES_DIR
from ..voice import files as F
from ..voice.library import slugify
from ..voice.store import Store
from . import dohoa, dung, hinh
from .moc import anchor, find
from .phim import CAT, IMAGE, Film

VIDEO = {".mp4", ".mov", ".mkv", ".webm"}
AUDIO = {".wav", ".mp3", ".m4a", ".ogg", ".flac"}
TEXTS = ("moc", "chu_lon", "chu", "hieu_ung")


# ---------- kiểm từng loại ----------
def _num(v, a: float, b: float, what: str) -> float:
    try:
        x = round(float(v), 3)
    except (TypeError, ValueError):
        raise ValueError(f"{what} phải là số") from None
    if not a <= x <= b:
        raise ValueError(f"{what} phải từ {a:g} tới {b:g}")
    return int(x) if x == int(x) else x


def _s(v, n: int = 120) -> str:
    return re.sub(r"[ \t]+", " ", str(v or "")).strip()[:n]


class _Edit:
    def __init__(self, store: Store, raw: dict, projects: Path):
        self.store, self.raw, self.projects = store, raw, projects.resolve()
        self.text = {x["id"]: x["t"] for x in store.lines()}; self.ids = set(self.text) | {"KET"}
        self.known = {v for v in _files(raw)}

    def file(self, rel, exts: set[str]) -> str:
        """File mới phải nằm trong projects/; đường dẫn đã có sẵn trong phim thì giữ."""
        rel = str(rel or "")
        if rel in self.known:
            return rel
        p = (self.store.root / rel).resolve()
        if not rel or Path(rel).is_absolute() or not p.is_relative_to(self.projects) or not p.is_file() or p.suffix.lower() not in exts:
            raise ValueError("Không tìm thấy file này trong thư mục projects")
        return rel

    def line(self, i) -> str:
        if i not in self.ids:
            raise ValueError(f"Không có câu {i}")
        return i

    def at(self, i: str, x: dict, must: bool = False) -> dict:
        """Vị trí chữ được bấm (p) hoặc cụm từ có sẵn (tu, lan) → cụm từ lưu trong phim.json."""
        t = self.text.get(i, "")
        if x.get("p") is not None:
            p = int(x["p"])
            if p == 0 and not must:
                return {"tu": ""}
            if not 0 <= p < len(t) or (p and not t[p - 1].isspace()):
                raise ValueError("Hãy bấm vào đầu một từ")
            return anchor(t, p)
        tu = str(x.get("tu") or "")
        if must and not tu:
            raise ValueError("Hãy chọn từ để đặt chữ")
        return {"tu": tu, **({"lan": int(x["lan"])} if int(x.get("lan") or 1) > 1 else {})}

    def source(self, k) -> str:
        if k not in self.raw["nguon"]:
            raise ValueError("Hãy chọn nguồn hình")
        return k

    def scene(self, i: str, c: dict) -> dict:
        n = self.raw["nguon"][self.source(c.get("nguon"))]; out = {**self.at(i, c), "nguon": c["nguon"], "giay": [_num(x, 0, 86400, "Giây bắt đầu") for x in (c.get("giay") or [0])[:8]]}
        if c.get("toc") not in (None, "", 1):
            out["toc"] = _num(c["toc"], .1, 4, "Tốc độ")
        if c.get("mo"):
            out["mo"] = True
        if c.get("ghi") is not None:
            out["ghi"] = _s(c["ghi"], 160)
        if c.get("do_hoa"):
            out["do_hoa"] = _s(c["do_hoa"], 40)
        if c.get("san"):
            out["san"] = self.file(c["san"], VIDEO)
        if c.get("cat"):
            out["cat"] = self.crop(c["cat"], n)
        return out

    def crop(self, cat: str, n: dict) -> str:
        cat = str(cat)
        if not CAT.fullmatch(cat):
            raise ValueError("Khung cắt phải có dạng rộng:cao:x:y")
        w, h, x, y = (int(v) for v in cat.split(":")); f = self.store.root / n.get("file", "")
        if f.is_file():
            W, H, _ = hinh.info(f)
            if w < 32 or h < 32 or x + w > W or y + h > H:
                raise ValueError(f"Khung cắt nằm ngoài hình ({W}×{H})")
        return cat

    # mỗi hàm: (khoá, giá trị mới, giá trị cũ) → giá trị ghi ra
    def nguon(self, k, v, old):
        if not old:
            raise ValueError("Không có nguồn này")
        out = {**old}
        if "ten" in v:
            out["ten"] = _s(v["ten"], 80)
        if "ghi" in v:
            out["ghi"] = _s(v["ghi"], 160)
        if "khong_ghi" in v:
            out["khong_ghi"] = bool(v["khong_ghi"])
        if "cat" in v:
            out["cat"] = self.crop(v["cat"], old) if v["cat"] else ""
        if "canh" in v and "canh" in old:
            out["canh"] = dohoa.clean(v["canh"])
        if "kieu" in v:
            out["kieu"] = _style(v["kieu"]) if v["kieu"] else ""
        if v.get("y_moc", 0) is None:
            out.pop("y_moc", None)
        elif "y_moc" in v:
            out["y_moc"] = _num(v["y_moc"], 0, 900, "Vị trí hộp ngày")
        return out

    def canh(self, i, v, old):
        L = [self.scene(self.line(i), c) for c in v]; pos = [find(self.text.get(i, ""), c["tu"], c.get("lan", 1)) if c["tu"] else 0 for c in L]
        ok = [p for p in pos if p >= 0]
        if len(set(ok)) != len(ok):
            raise ValueError("Từ này đã có một cảnh. Hãy sửa cảnh đó")
        return [c for _, c in sorted(zip([p if p >= 0 else 10 ** 6 for p in pos], L), key=lambda x: x[0])]

    def goc(self, i, v, old):
        self.line(i); k = self.source(v.get("nguon")); dai = _num(v.get("dai"), .5, 600, "Độ dài")
        subs = [[_num(a, 0, dai, "Giờ phụ đề"), _num(b, 0, dai, "Giờ phụ đề"), _s(t, 200)] for a, b, t in v.get("phu_de") or [] if _s(t)]
        if any(a >= b for a, b, _ in subs) or any(x[1] > y[0] + .01 for x, y in zip(subs, subs[1:])):
            raise ValueError("Phụ đề tiếng gốc phải theo thứ tự và không chồng nhau")
        keep = {x: old[x] for x in ("hinh", "tieng") if old and x in old and old.get("nguon") == k and old.get("tu") == v.get("tu")}
        return {**keep, "nguon": k, "tu": _num(v.get("tu"), 0, 86400, "Giây bắt đầu"), "dai": dai, "phu_de": subs}

    def chuong(self, n, v, old):
        int(n); old = {"ten": old} if isinstance(old, str) else old or {"hien": False}            # chương chưa khai thì chưa hiện thẻ
        out = {**old, **({"ten": _s(v["ten"], 80)} if "ten" in v else {}), **{k: bool(v[k]) for k in ("hien", "phai") if k in v}}
        if not out.get("ten"):
            raise ValueError("Chương cần có tên")
        return out

    def nhac(self, n, v, old):
        int(n); return {"file": self.file(v.get("file"), AUDIO), "tu": _num(v.get("tu") or 0, 0, 3600, "Giây bắt đầu")}

    def text_item(self, sec, x):
        i = self.line(x.get("cau")); out = {"cau": i, **self.at(i, x, True)}
        het = lambda: {"het": self.at(i, {"p": x["het_p"]}, True)["tu"]} if x.get("het_p") else {"het": x["het"]} if x.get("het") not in (None, "") else {}
        if sec == "moc":
            out |= {"ngay": _s(x.get("ngay"), 30), "dia": _s(x.get("dia"), 60), "chu": _s(x.get("chu"), 60), **het()}
        elif sec == "chu_lon":
            out |= {"to": _s(x.get("to"), 40), "nho": _s(x.get("nho"), 60)}
        elif sec == "chu":
            out |= {"chu": _s(x.get("chu"), 80), "x": _num(x.get("x", 960), 0, 1920, "Vị trí ngang"), "y": _num(x.get("y", 920), 0, 1080, "Vị trí dọc"), "co": _num(x.get("co", 110), 20, 300, "Cỡ chữ"), **het()}
        else:
            out |= {"file": self.file(x.get("file"), AUDIO), "lech": _num(x.get("lech") or 0, -10, 10, "Lệch"), "db": _num(x.get("db") or 0, -40, 12, "Độ to")}
        if not out.get({"moc": "ngay", "chu_lon": "to", "chu": "chu", "hieu_ung": "file"}[sec]):
            raise ValueError("Chưa nhập chữ")
        return out


def _style(s: str) -> str:
    if not re.fullmatch(r"[\w-]+", str(s)) or not (STYLES_DIR / f"{s}.css").exists():
        raise ValueError("Không có phong cách đồ hoạ này")
    return s


def _files(raw: dict):
    yield from (n["file"] for n in raw["nguon"].values() if n.get("file"))
    yield from (x["file"] for x in [*raw["nhac"].values(), *raw["hieu_ung"]] if x.get("file"))
    yield from (c["san"] for C in raw["canh"].values() for c in C if c.get("san"))


def _raw(store: Store) -> dict:
    raw = F.read_json(store.root / "phim.json", {})
    return {**{k: {} for k in ("nguon", "canh", "goc", "chuong", "nhac", "am")}, **{k: [] for k in TEXTS}, **raw}


def save(store: Store, sua: dict, etag: str | None, projects: Path) -> str:
    """sua: {"canh": {câu: [...]}, "nguon": {khoá: {...}}, "moc": [...], …}. Danh sách rỗng hoặc None ở canh, goc, nhac là bỏ."""
    store._writable()
    with F.lock(store.root):
        path = store.root / "phim.json"; raw = _raw(store)
        if etag is not None and F.etag(path) != etag:
            raise F.Conflict("Phim đã được sửa ở nơi khác. Trang vừa tải lại, hãy làm lại bước này")
        e = _Edit(store, raw, projects)
        for sec, v in sua.items():
            if sec in ("nguon", "canh", "goc", "chuong", "nhac"):
                for k, x in v.items():
                    if not x and sec != "nguon":
                        raw[sec].pop(k, None)
                    else:
                        raw[sec][k] = getattr(e, sec)(k, x or {}, raw[sec].get(k))
            elif sec in TEXTS:
                raw[sec] = [e.text_item(sec, x) for x in v[:500]]
            elif sec == "am":
                raw["am"] = {**raw["am"], **{k: _num(x, -40, 0, "Mức âm") for k, x in v.items() if k in ("nhac", "ha")}}
            elif sec == "ket":
                raw["ket"] = _num(v or 0, 0, 120, "Đoạn kết")
            elif sec == "logo":
                raw["logo"] = bool(v)
            elif sec == "kieu_do_hoa":
                raw["kieu_do_hoa"] = _style(v)
            else:
                raise ValueError(f"Không sửa được mục {sec}")
        return F.write_json(path, raw, backup_in=store.root)


def add_source(store: Store, name: str, **info) -> str:
    """Thêm một nguồn, trả về khoá của nó."""
    store._writable()
    with F.lock(store.root):
        raw = _raw(store); base = (slugify(name) or "nguon")[:24].strip("_"); k, n = base, 2
        while k in raw["nguon"]:
            k, n = f"{base}_{n}", n + 1
        raw["nguon"][k] = {"ten": _s(name, 80), "ghi": "", **info}
        F.write_json(store.root / "phim.json", raw, backup_in=store.root)
    return k


def replace_source(store: Store, k: str, rel: str, name: str) -> bool:
    """Đổi file của một nguồn, giữ nguyên các cảnh đã gắn. Trả về đúng nếu phải bỏ khung cắt vì hình mới có cỡ khác."""
    store._writable()
    with F.lock(store.root):
        raw = _raw(store); n = raw["nguon"].get(k)
        if not n or "canh" in n:
            raise ValueError("Không có nguồn phim, ảnh này")
        same = Path(n.get("file") or "").name == name; n["file"] = rel
        if not same:                                                 # file khác: chỗ chuyển cảnh và kênh YouTube ghi cho file cũ không còn đúng
            n.pop("diem_cat", None); n.pop("yt", None)
        W, H, _ = hinh.info(store.root / rel); lost = False
        for x in [n, *(c for C in raw["canh"].values() for c in C if c["nguon"] == k)]:
            if x.get("cat"):
                w, h, a, b = (int(v) for v in x["cat"].split(":"))
                if a + w > W or b + h > H:
                    x.pop("cat"); lost = True
        F.write_json(store.root / "phim.json", raw, backup_in=store.root)
    return lost


# ---------- xem ----------
def _source_view(film: Film, k: str, n: dict, projects: Path) -> dict:
    out = {x: n[x] for x in ("ten", "ghi", "khong_ghi", "cat", "canh", "kieu", "y_moc", "yt") if x in n}
    if "canh" in n:
        return {**out, "loai": "do_hoa"}
    f = film.path(n.get("file") or "khong_co")
    if not f.is_file():
        return {**out, "loai": "thieu", "file": Path(n.get("file") or "").name}
    try:
        w, h, dai = hinh.info(f)
    except (FFmpegError, ValueError):
        return {**out, "loai": "thieu", "file": f.name}
    real = f.resolve()
    return {**out, "loai": "anh" if f.suffix.lower() in IMAGE else "phim", "w": w, "h": h, "dai": round(dai, 1), "file": f.name,
            "url": str(real.relative_to(projects)) if real.is_relative_to(projects) else ""}


def view(store: Store, projects: Path) -> dict:
    """Mọi thứ các trang của phim tư liệu cần. Không ghi gì vào phim chưa có phim.json."""
    projects = projects.resolve(); have = (store.root / "phim.json").exists(); base = {
        "slug": store.root.name, "title": store.title, "locked": store.locked, "chot": store.info.get("chot"), "versions": release.versions(store.root) if (store.root / "ban_xuat").exists() else [],
        "co_phim": have, "nhap_duoc": not have and (store.root / "cong_cu/kich_hinh.py").exists(), "etag": F.etag(store.root / "phim.json"), "chapters": store.chapters(store.lines())}
    film = Film(store); d = film.d; text = {x["id"]: x["t"] for x in store.lines()}
    p = lambda i, x: 0 if not x.get("tu") else find(text.get(i, ""), x["tu"], x.get("lan", 1))
    at = {"canh": {i: [p(i, c) for c in C] for i, C in d["canh"].items()}, **{k: [p(x["cau"], x) for x in d[k]] for k in TEXTS}}
    moc, bad = None, [{"id": "", "msg": x} for x in film.problems()]
    if not have:
        bad.append({"id": "", "msg": "Phim chưa có hình nào"})
    if have and store.lines():
        try:
            _, m, bad = dung.plan(store, measure=False)
            moc = {"T": m["T"], "fps": d["nhip"]["fps"], "O": {o["id"]: [round(o["s"], 2), round(o["e"], 2)] for o in m["O"]}, "S": [[s["id"], s["i"], s["a"], s["b"]] for s in m["S"]]}
        except (ValueError, FFmpegError) as e:
            bad = [{"id": "", "msg": str(e)}] + bad
    ls = lambda sub: sorted(f"{sub}/{f.name}" for f in (store.root / sub).glob("*") if f.suffix.lower() in AUDIO and f.name[0] != ".")
    thu = store.root / "ban_xuat/xem_thu.mp4"
    return {**base, "phim": {k: d[k] for k in ("canh", "goc", "chuong", "nhac", *TEXTS, "am", "ket", "logo", "kieu_do_hoa")}, "nguon": {k: _source_view(film, k, n, projects) for k, n in d["nguon"].items()},
            "vi_tri": at, "moc": moc, "bad": bad, "nhac_co": sorted({*ls("nhac"), *(x["file"] for x in d["nhac"].values())}), "tieng_co": sorted({*ls("tieng_dong"), *(x["file"] for x in d["hieu_ung"])}),
            "lop": dohoa.names(film, dung.cache_of(store)) if have else [], "xem_thu": int(thu.stat().st_mtime) if thu.exists() else 0}


def frame(store: Store, k: str, giay: float, cat: str = "", goc: bool = False) -> Path:
    """Một khung hình nhỏ của nguồn. goc: không cắt, để kéo khung cắt."""
    film, cache = Film(store), dung.cache_of(store); n = film.d["nguon"][k]
    if "canh" in n:
        return dohoa.still(film, n, cache)
    f = film.path(n.get("file") or "khong_co")
    if not f.is_file():
        raise FileNotFoundError(k)
    cat = "" if goc else cat or n.get("cat", "")
    if cat and not CAT.fullmatch(cat):
        raise ValueError("Khung cắt không hợp lệ")
    img = f.suffix.lower() in IMAGE; st = f.stat(); c = key("khung1", str(f), st.st_mtime_ns, st.st_size, 0 if img else round(giay, 2), cat); out = cache.path("khung", c, "jpg")
    if not cache.has("khung", c, "jpg"):
        ss = [] if img else ["-ss", str(max(0, min(giay, hinh.info(f)[2] - .2)))]
        with cache.make("khung", c, "jpg", f"{n.get('ten') or k} @{giay:.1f} s") as tmp:
            r = subprocess.run(["ffmpeg", "-y", "-v", "error", *ss, "-i", str(f), "-frames:v", "1", "-vf", (f"crop={cat}," if cat else "") + "scale=640:-2", "-q:v", "4", str(tmp)], capture_output=True, text=True)
            if r.returncode or not tmp.stat().st_size:
                raise FFmpegError(r.stderr[-300:])
    return out
