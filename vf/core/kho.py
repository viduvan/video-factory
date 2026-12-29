"""Kho tư liệu: mọi thứ máy tạo ra được ghi vào cơ sở dữ liệu và giữ lâu dài, dùng chung cho mọi phim.

<projects>/_kho/kho.db                         SQLite: mỗi tư liệu một dòng (loại, khoá, mô tả, cách tạo, phim nào dùng), chữ nằm luôn trong dòng
<projects>/_kho/<loại>/<2 ký tự>/<khoá>.<đuôi>  file âm thanh, hình, phim: để ngoài SQLite vì một file có thể hàng trăm MB

Khoá là mã băm của mọi thứ ảnh hưởng tới kết quả: cùng đầu vào thì lấy lại, không tạo lần nữa.
Chỉ có dòng trong cơ sở dữ liệu mới tính là có: file dở vì dừng giữa chừng không bao giờ được dùng.
"""
from __future__ import annotations
import contextlib, hashlib, json, os, shutil, sqlite3, time, unicodedata, uuid
from pathlib import Path
from typing import Any

SCHEMA = """
CREATE TABLE IF NOT EXISTS tu_lieu(id INTEGER PRIMARY KEY, loai TEXT NOT NULL, khoa TEXT NOT NULL, duoi TEXT NOT NULL, tep TEXT, chu TEXT, mo_ta TEXT NOT NULL DEFAULT '',
  tim TEXT NOT NULL DEFAULT '', tt TEXT NOT NULL DEFAULT '{}', giay REAL, byte INTEGER NOT NULL DEFAULT 0, luc TEXT NOT NULL, UNIQUE(loai, khoa, duoi));
CREATE TABLE IF NOT EXISTS dung(tl INTEGER NOT NULL REFERENCES tu_lieu(id) ON DELETE CASCADE, du_an TEXT NOT NULL, luc TEXT NOT NULL, PRIMARY KEY(tl, du_an));
CREATE TABLE IF NOT EXISTS nap(du_an TEXT PRIMARY KEY, luc TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS theo_du_an ON dung(du_an);
"""
# Loại chỉ dùng để dựng nhanh hơn, tạo lại được bất cứ lúc nào từ thứ khác. Các loại còn lại là tư liệu.
PHU = ("norm", "trim", "tieng", "khung", "lop", "diemcat", "llm")
OLD = ("tts", "music", "img", "canh", "norm", "tieng", "khung", "llm", "diemcat")      # loại nhận lại được từ .vfcache cũ


def key(*parts: Any) -> str:
    raw = json.dumps(parts, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def plain(s: str) -> str:
    """Chữ thường không dấu, để tìm "ha noi" ra "Hà Nội"."""
    return "".join(c for c in unicodedata.normalize("NFD", s.lower().replace("đ", "d")) if not unicodedata.combining(c))


def folder(projects: Path) -> Path:
    return Path(os.environ.get("VF_KHO") or Path(projects) / "_kho")


def seconds(f: Path) -> float | None:
    from .ffmpeg import duration
    try:
        return duration(f)
    except Exception:
        return None


def of(root: Path) -> "Kho":
    """Kho dùng cho phim ở thư mục root: nằm cạnh các phim. Mẫu trong examples/ dùng kho của projects/."""
    root, repo = Path(root).resolve(), Path(__file__).resolve().parents[2]
    k = Kho(folder(repo / "projects" if root.parent == repo / "examples" else root.parent), root.name)
    if (root / ".vfcache").is_dir():
        k.adopt(root)
    return k


class Kho:
    def __init__(self, root: Path, du_an: str = ""):
        self.root, self.du_an, self._seen = Path(root).resolve(), du_an, set()
        self.root.mkdir(parents=True, exist_ok=True)
        if not (self.root / "kho.db").exists() or not self._ready():
            import fcntl
            with open(self.root / ".khoa", "w") as f:                          # nhiều tiến trình cùng mở lần đầu
                fcntl.flock(f, fcntl.LOCK_EX)
                with self._db() as db:
                    db.execute("PRAGMA journal_mode=WAL"); db.executescript(SCHEMA)

    def _ready(self) -> bool:
        with self._db() as db:
            return bool(db.execute("SELECT 1 FROM sqlite_master WHERE name='theo_du_an'").fetchone())

    @contextlib.contextmanager
    def _db(self):
        db = sqlite3.connect(self.root / "kho.db", timeout=30); db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys=ON"); db.execute("PRAGMA synchronous=NORMAL")
            with db:
                yield db
        finally:
            db.close()

    # ---------- dùng khi dựng ----------
    def path(self, loai: str, k: str, ext: str) -> Path:
        """Chỗ của tư liệu; đuôi rỗng nghĩa là cả một thư mục. Chỉ đọc sau khi has() đúng."""
        return self.root / loai / k[:2] / (f"{k}.{ext}" if ext else k)

    def has(self, loai: str, k: str, ext: str, mo_ta: str = "") -> bool:
        """mo_ta: điền cho tư liệu cũ chưa có mô tả."""
        with self._db() as db:
            r = db.execute("SELECT id, mo_ta FROM tu_lieu WHERE loai=? AND khoa=? AND duoi=?", (loai, k, ext)).fetchone()
            if r is None or not self.path(loai, k, ext).exists():
                return False
            if mo_ta and not r["mo_ta"]:
                db.execute("UPDATE tu_lieu SET mo_ta=?, tim=? WHERE id=?", (mo_ta[:2000], plain(mo_ta)[:2000], r["id"]))
            self._use(db, r["id"])
        return True

    @contextlib.contextmanager
    def make(self, loai: str, k: str, ext: str, mo_ta: str = "", **tt):
        """Tạo tư liệu ở chỗ tạm được trao; xong mới vào kho. Lỗi hoặc dừng giữa chừng thì không để lại gì."""
        fin = self.path(loai, k, ext); fin.parent.mkdir(parents=True, exist_ok=True)
        tmp = fin.with_name(f".tam_{uuid.uuid4().hex[:8]}_{fin.name}")
        if not ext:
            tmp.mkdir()
        try:
            yield tmp
            if ext:
                if not tmp.exists() or not tmp.stat().st_size:
                    raise RuntimeError(f"Không tạo được {loai}: file rỗng")
                tmp.replace(fin)
            else:
                shutil.rmtree(fin, ignore_errors=True)                        # còn sót từ lần dừng ngay trước khi ghi dòng
                with contextlib.suppress(OSError):                            # tiến trình khác vừa tạo xong cùng thứ
                    tmp.rename(fin)
            self._add(loai, k, ext, fin, None, mo_ta, tt)
        finally:
            shutil.rmtree(tmp, ignore_errors=True) if tmp.is_dir() else tmp.unlink(missing_ok=True)

    def text(self, loai: str, k: str) -> str | None:
        with self._db() as db:
            r = db.execute("SELECT id, chu FROM tu_lieu WHERE loai=? AND khoa=? AND duoi=''", (loai, k)).fetchone()
            if r is None:
                return None
            self._use(db, r["id"]); return r["chu"]

    def put_text(self, loai: str, k: str, chu: str, mo_ta: str = "", **tt) -> str:
        self._add(loai, k, "", None, chu, mo_ta, tt); return chu

    def note(self, loai: str, file: Path, mo_ta: str = "", luc: str = "", **tt) -> None:
        """Ghi vào kho một file nằm trong thư mục phim (lượt thu, bản xuất); file ở nguyên chỗ cũ."""
        file = Path(file).resolve(); self._add(loai, os.path.relpath(file, self.root.parent), "", file, None, mo_ta, tt, luc)

    def forget(self, *dirs: Path) -> None:
        """Thôi ghi nhớ các file trong những thư mục này (sắp bị ghi đè hoặc xoá); không xoá file."""
        with self._db() as db:
            for d in dirs:
                db.execute("DELETE FROM tu_lieu WHERE khoa=tep AND substr(tep,1,?)=?", (len(r := os.path.relpath(Path(d).resolve(), self.root.parent) + "/"), r))

    def forget_file(self, f: Path) -> None:
        with self._db() as db:
            db.execute("DELETE FROM tu_lieu WHERE khoa=tep AND tep=?", (os.path.relpath(Path(f).resolve(), self.root.parent),))

    # Tư liệu chỉ của một dự án: file nằm trong thư mục của nó, hoặc trong kho mà không dự án nào khác dùng.
    ONLY = ("(substr(tep,1,length(:p))=:p OR (EXISTS(SELECT 1 FROM dung WHERE tl=id AND du_an=:d) AND NOT EXISTS(SELECT 1 FROM dung WHERE tl=id AND du_an<>:d)"
            " AND (tep IS NULL OR substr(tep,1,length(:k))=:k)))")

    def _only(self, d: Path) -> dict:
        return {"d": d.name, "p": os.path.relpath(d, self.root.parent) + "/", "k": self.root.name + "/"}

    def only(self, d: Path) -> tuple[int, int]:
        """(số tư liệu, số byte trong kho) sẽ mất khi xoá dự án."""
        a = self._only(d)
        with self._db() as db:
            return tuple(db.execute(f"SELECT count(*), coalesce(sum(CASE WHEN substr(tep,1,length(:k))=:k THEN byte END),0) FROM tu_lieu WHERE {self.ONLY}", a).fetchone())

    def drop(self, d: Path) -> int:
        """Xoá mọi dữ liệu của một dự án khỏi kho. Tư liệu dự án khác cũng dùng thì giữ lại."""
        a = self._only(d)
        with self._db() as db:
            rows = db.execute(f"SELECT tep FROM tu_lieu WHERE {self.ONLY}", a).fetchall()
            db.execute(f"DELETE FROM tu_lieu WHERE {self.ONLY}", a)
            db.execute("DELETE FROM dung WHERE du_an=?", (d.name,)); db.execute("DELETE FROM nap WHERE du_an=?", (d.name,))
        for r in rows:                                                              # dòng mất trước, file sau: dừng giữa chừng không để lại dòng trỏ vào chỗ trống
            if r["tep"] and (f := (self.root.parent / r["tep"])).resolve().is_relative_to(self.root):
                shutil.rmtree(f, ignore_errors=True) if f.is_dir() else f.unlink(missing_ok=True)
        return len(rows)

    def _add(self, loai, k, ext, file, chu, mo_ta, tt, luc="") -> None:
        tt = dict(tt); giay = tt.pop("giay", None)
        if file and giay is None and file.suffix in (".wav", ".mp4", ".m4a"):
            giay = seconds(file)
        byte = len(chu.encode()) if chu is not None else sum(p.stat().st_size for p in file.rglob("*") if p.is_file()) if file.is_dir() else file.stat().st_size
        with self._db() as db:
            db.execute("INSERT INTO tu_lieu(loai,khoa,duoi,tep,chu,mo_ta,tim,tt,giay,byte,luc) VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(loai,khoa,duoi) DO UPDATE SET "
                       "tep=excluded.tep, chu=excluded.chu, mo_ta=excluded.mo_ta, tim=excluded.tim, tt=excluded.tt, giay=excluded.giay, byte=excluded.byte",
                       (loai, k, ext, os.path.relpath(file, self.root.parent) if file else None, chu, mo_ta[:2000], plain(mo_ta)[:2000], json.dumps(tt, ensure_ascii=False, default=str), giay, byte, luc or time.strftime("%Y-%m-%d %H:%M:%S")))
            self._use(db, db.execute("SELECT id FROM tu_lieu WHERE loai=? AND khoa=? AND duoi=?", (loai, k, ext)).fetchone()[0])

    def _use(self, db, i: int) -> None:
        if self.du_an and i not in self._seen:
            db.execute("INSERT OR IGNORE INTO dung VALUES(?,?,?)", (i, self.du_an, time.strftime("%Y-%m-%d %H:%M:%S"))); self._seen.add(i)

    # ---------- xem và dùng lại ----------
    def find(self, loai: list[str], tim: str = "", du_an: str = "", bo: int = 0, lay: int = 60) -> tuple[int, list[dict]]:
        w, a = [f"loai IN ({','.join('?' * len(loai))})"], list(loai)
        for x in plain(tim).split():
            w.append("tim LIKE ? ESCAPE '\\'"); a.append("%" + x.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%")
        if du_an:
            w.append("id IN (SELECT tl FROM dung WHERE du_an=?)"); a.append(du_an)
        with self._db() as db:
            n = db.execute(f"SELECT count(*) FROM tu_lieu WHERE {' AND '.join(w)}", a).fetchone()[0]
            return n, [self._row(db, r) for r in db.execute(f"SELECT * FROM tu_lieu WHERE {' AND '.join(w)} ORDER BY luc DESC, id DESC LIMIT ? OFFSET ?", [*a, lay, bo])]

    def get(self, i: int) -> dict:
        with self._db() as db:
            r = db.execute("SELECT * FROM tu_lieu WHERE id=?", (i,)).fetchone()
            if r is None:
                raise KeyError(i)
            return self._row(db, r)

    def _row(self, db, r) -> dict:
        f = self.root.parent / r["tep"] if r["tep"] else None
        return {"id": r["id"], "loai": r["loai"], "tep": r["tep"], "mo_ta": r["mo_ta"], "tt": json.loads(r["tt"]), "giay": r["giay"], "byte": r["byte"], "luc": r["luc"],
                "mat": bool(f) and not f.exists(), "du_an": [x[0] for x in db.execute("SELECT du_an FROM dung WHERE tl=? ORDER BY luc", (r["id"],))]}

    def sizes(self) -> dict[str, dict]:
        with self._db() as db:
            return {r[0]: {"n": r[1], "byte": r[2]} for r in db.execute("SELECT loai, count(*), sum(byte) FROM tu_lieu GROUP BY loai")}

    def projects(self) -> list[str]:
        with self._db() as db:
            return [r[0] for r in db.execute("SELECT DISTINCT du_an FROM dung ORDER BY du_an")]

    def clean(self) -> int:
        """Bỏ các phần phụ (tạo lại được), giữ mọi tư liệu và câu trả lời của Qwen3. Trả về số byte đã trả lại."""
        drop, freed = [x for x in PHU if x not in ("llm", "diemcat")], 0
        with self._db() as db:
            freed = db.execute(f"SELECT coalesce(sum(byte),0) FROM tu_lieu WHERE loai IN ({','.join('?' * len(drop))})", drop).fetchone()[0]
            db.execute(f"DELETE FROM tu_lieu WHERE loai IN ({','.join('?' * len(drop))})", drop)
        for x in drop:
            shutil.rmtree(self.root / x, ignore_errors=True)
        self._seen.clear()
        return freed

    # ---------- nhận tư liệu có từ trước ----------
    def adopt(self, root: Path) -> int:
        """Nhận tư liệu cũ của một phim, một lần: .vfcache (nối cứng, không tốn thêm đĩa), lượt thu, bản xuất. Không ghi gì vào thư mục phim."""
        root = Path(root).resolve(); me = Kho(self.root, root.name); n = 0
        with self._db() as db:
            if db.execute("SELECT 1 FROM nap WHERE du_an=?", (root.name,)).fetchone():
                return 0
        at = lambda f: time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(f.stat().st_mtime))
        for loai in OLD:
            for f in sorted((root / ".vfcache" / loai).glob("*.*")):
                if not f.is_file() or not f.stat().st_size or f.name.startswith(("tam_", ".")):
                    continue
                k, ext = f.stem, f.suffix[1:]
                if ext == "txt":
                    me._add(loai, k, "", None, f.read_text(encoding="utf-8"), "", {}, at(f)); n += 1; continue
                fin = self.path(loai, k, ext); fin.parent.mkdir(parents=True, exist_ok=True)
                if not fin.exists():
                    try:
                        os.link(f, fin)
                    except OSError:
                        shutil.copy2(f, fin)
                with self._db() as db:
                    old = db.execute("SELECT 1 FROM tu_lieu WHERE loai=? AND khoa=? AND duoi=?", (loai, k, ext)).fetchone()
                if old:
                    me.has(loai, k, ext)
                else:
                    me._add(loai, k, ext, fin, None, "", {}, at(f))
                n += 1
        for j in sorted((root / "giong/luot").glob("*/*.json")):
            with contextlib.suppress(ValueError, KeyError, OSError):
                x = json.loads(j.read_text(encoding="utf-8")); me.note("giong", j.with_suffix(".wav"), x["t"], x.get("luc") or at(j), giay=x.get("dai"), diem=x.get("diem"), giong=x.get("giong")); n += 1
        for j in sorted((root / "ban_xuat").glob("v*.json")):
            with contextlib.suppress(ValueError, KeyError, OSError):
                x = json.loads(j.read_text(encoding="utf-8")); me.note("phim", root / x["file"], x["ten"], x.get("luc") or at(j), giay=x.get("giay"), n=x["n"]); n += 1
        for f in [*root.glob("*ban_chot*.mp4"), *(p for p in (root / "out").glob("*.mp4") if not any((root / "ban_xuat").glob("v*.json")) and not p.name.startswith(("_", "bg", "video_noaudio")))]:
            me.note("phim", f, f"{root.name}: {f.stem}", at(f)); n += 1
        with self._db() as db:
            db.execute("INSERT OR IGNORE INTO nap VALUES(?,?)", (root.name, time.strftime("%Y-%m-%d %H:%M:%S")))
        return n


def adopt_all(projects: Path) -> None:
    """Nhận tư liệu cũ của mọi phim, mỗi phim một lần."""
    k = Kho(folder(projects))
    for d in sorted(Path(projects).iterdir()):
        if d.is_dir() and not d.is_symlink() and d.name[0] not in "._":
            k.adopt(d)
