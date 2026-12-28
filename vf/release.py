"""Các bản xuất của một phim: ban_xuat/v<N>_<tên>.mp4|.m4a|.vi.srt|.json. Mỗi lần xuất là một bản mới."""
from __future__ import annotations
import hashlib, re, shutil, tempfile, time
from pathlib import Path
from .core import kho
from .voice import files as F
from .voice.library import slugify


def folder(root: Path) -> Path:
    out = root / "ban_xuat"; out.mkdir(exist_ok=True)
    for d in out.glob(".tam_*"):                              # còn sót khi máy tắt giữa chừng
        if d.stat().st_mtime < time.time() - 6 * 3600:
            shutil.rmtree(d, ignore_errors=True)
    return out


def versions(root: Path) -> list[dict]:
    return sorted((F.read_json(p) for p in (root / "ban_xuat").glob("v*.json")), key=lambda r: -r["n"])


def add(root: Path, name: str, film: Path, srt: Path, info: dict) -> dict:
    """Chuyển bản vừa dựng vào ban_xuat; json ghi sau cùng: có json nghĩa là bản đã trọn vẹn."""
    out = folder(root)
    with F.lock(root):
        n = max([int(m[1]) for p in out.iterdir() if (m := re.match(r"v(\d+)_", p.name))], default=0) + 1
        stem = f"v{n}_{slugify(name) or 'phim'}"
        info = {"n": n, "ten": name, "file": f"ban_xuat/{stem}{film.suffix}", "srt": f"ban_xuat/{stem}.vi.srt", **info, "luc": time.strftime("%Y-%m-%d %H:%M")}
        film.replace(out / f"{stem}{film.suffix}"); srt.replace(out / f"{stem}.vi.srt")
        F.write_json(out / f"{stem}.json", info)
    kho.of(root).note("phim", root / info["file"], name, giay=info.get("giay"), n=n)
    return info


def _sha(f: Path) -> str:
    h = hashlib.sha256()
    with open(f, "rb") as r:
        while b := r.read(1 << 20):
            h.update(b)
    return h.hexdigest()[:16]


def keep(proj, res: dict) -> list[dict]:
    """Giữ bản phim mà `vf run` / `vf agents run` vừa dựng trong out/ (lần sau out/ bị ghi đè). Bản không đổi thì không lưu lại."""
    films = {"": res["video"]} if res.get("video") else {x: res[x] for x in ("vi", "en") if res.get(x)} or ({"": res["nosub"]} if res.get("nosub") else {})
    out = proj.p(proj.out_dir); got = []
    for lang, f in films.items():
        f = Path(f)
        if not f.exists():
            continue
        name = (proj.publish.title or proj.name) + (f" ({lang})" if lang and len(films) > 1 else ""); sha = _sha(f); have = versions(proj.root)
        same = next((x for x in have if x["ten"] == name), None)
        if same and same.get("sha") == sha:
            got.append(same); continue
        with tempfile.TemporaryDirectory(dir=folder(proj.root), prefix=".tam_") as d:
            film, srt = Path(d) / f"phim{f.suffix}", Path(d) / "phim.srt"
            shutil.copyfile(f, film); s = out / f"{proj.name}.{lang or 'vi'}.srt"
            shutil.copyfile(s, srt) if s.exists() else srt.write_text("")
            got.append(add(proj.root, name, film, srt, {"loai": "video", "giay": round(kho.seconds(film) or 0, 1), "sha": sha}))
    kho.of(proj.root).forget(out)
    return got
