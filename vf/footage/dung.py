"""Xuất phim tư liệu: mốc → tiếng → cảnh → chữ → ghép → đo. Xem thử 540p hoặc bản đầy đủ, cả phim hoặc vài chương."""
from __future__ import annotations
import re, subprocess, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from .. import release
from ..core.audio import Cue
from ..core import kho
from ..core.kho import Kho, key
from ..core.video import enc
from ..core.video.brand import watermark_filter
from ..voice import files as F
from ..voice.store import Store
from . import chu, dohoa, hinh, moc, tieng
from .phim import Film

FONTS = Path(__file__).resolve().parents[1] / "motion" / "fonts"


def cache_of(store: Store) -> Kho:
    return kho.of(store.root)


def plan(store: Store, measure: bool = True) -> tuple[Film, dict, list[dict]]:
    """(phim, mốc, mọi điều cần sửa). Dùng cho cả giao diện lẫn khi xuất."""
    film = Film(store); m = moc.build(film, hinh.cut_points(film, cache_of(store), measure)); E, lost = chu.events(m, film.d)
    m["E"] = E
    return film, m, [{"id": "", "msg": x} for x in film.problems()] + m["bad"] + lost + dohoa.check(film, m) + hinh.check(film, m["S"], film.d["nhip"]["fps"])


def _audio(film: Film, m: dict, cache: Kho) -> Path:
    """Bản trộn cả phim, chỉ trộn lại khi giọng, nhạc hoặc mốc đổi."""
    d = film.d; stamp = lambda p: (str(p), p.stat().st_mtime_ns, p.stat().st_size) if p.is_file() else str(p)
    used = [film.root / f"giong/cau/{o['id']}.wav" for o in m["O"] if o.get("t")] + [film.path(x["file"]) for x in [*d["nhac"].values(), *d["hieu_ung"]]]
    used += [film.path(g.get("tieng") or d["nguon"][g["nguon"]]["file"]) for g in d["goc"].values()]
    k = key("tieng1", [stamp(p) for p in used], [(o["id"], o["ch"], o["s"], o["v"], o["d"]) for o in m["O"]], m["T"], d["goc"], sorted(d["nhac"].items()), d["hieu_ung"], d["am"], d["nhip"], film.store.proj.audio.loudness_lufs)
    out = cache.path("tieng", k, "wav")
    if not cache.has("tieng", k, "wav"):
        with cache.make("tieng", k, "wav", f"{film.store.title}: bản trộn") as tmp:
            tieng.mix(film, m, tmp)
    return out


def _black(film: Path) -> list[str]:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(film), "-an", "-vf", "scale=320:-2,blackdetect=d=0.3:pix_th=0.06", "-f", "null", "-"], capture_output=True, text=True).stderr
    return re.findall(r"black_start:([\d.]+)", p)


def export(store: Store, chs: list[int] | None = None, name: str = "", kind: str = "video", say=lambda **k: None) -> dict:
    """kind: video (1080p, có số phiên bản) | thu (540p, ban_xuat/xem_thu.mp4). chs: các chương liền nhau, None là cả phim."""
    store._writable()
    step = lambda i, msg: say(done=i, total=100, msg=msg)
    step(0, "Tính mốc"); film, m, bad = plan(store); d, O, fps = film.d, m["O"], film.d["nhip"]["fps"]
    heavy = [x["msg"] for x in bad if x.get("nang")]
    if heavy or not m["S"]:
        raise ValueError(heavy[0] + (f" (và {len(heavy) - 1} cảnh nữa)" if len(heavy) > 1 else "") if heavy else "Phim chưa có hình nào")
    if chs is None:
        fa, fb = 0, round(m["T"] * fps)
    else:
        pick = [i for i, o in enumerate(O) if o["ch"] in chs]
        if not pick or pick != list(range(pick[0], pick[-1] + 1)):
            raise ValueError("Hãy chọn các chương liền nhau")
        fa, fb = round(O[pick[0]]["s"] * fps), round((O[pick[-1] + 1]["s"] if pick[-1] + 1 < len(O) else m["T"]) * fps)
    A, B = fa / fps, fb / fps
    S = [{**s, "a": max(s["a"], fa), "b": min(s["b"], fb), "ss": s["ss"] + max(0, fa - s["a"]) / fps * s["toc"]} for s in m["S"] if s["a"] < fb and s["b"] > fa]
    v = store.proj.video.model_copy(update={"fps": fps, **({"width": 960, "height": 540} if kind == "thu" else {})}); cache, out = cache_of(store), release.folder(store.root)
    with tempfile.TemporaryDirectory(dir=out, prefix=".tam_") as t, ThreadPoolExecutor(2) as side:
        tmp = Path(t); step(2, "Trộn tiếng và vẽ đồ hoạ"); mixing = side.submit(_audio, film, m, cache)      # tiếng và hình không chờ nhau
        bad += dohoa.prepare(film, m, S, cache, lambda i, n: step(8 + 12 * i // n, f"Vẽ đồ hoạ {i}/{n}"))
        clips = hinh.render(film, S, v, cache, lambda done, total, msg: step(20 + 45 * done // total, f"{msg} {done}/{total}"))
        step(63, "Chờ trộn tiếng"); sound = mixing.result()
        step(65, "Ghép phim"); (tmp / "ds.txt").write_text("".join(f"file '{str(p).replace(chr(39), chr(39) + chr(92) + chr(39) * 2)}'\n" for p in clips), encoding="utf-8")
        chu.write_ass(chu.cut_window(m["E"], A, B, 1), tmp / "chu.ass"); subs = chu.cut_window(chu.subtitles(O, d), A, B); srt = chu.write_srt(subs, tmp / "phu_de.srt")
        esc = lambda p: str(p).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
        b = store.proj.brand; vf = [f"setpts=N/{fps}/TB", f"ass='{esc(tmp / 'chu.ass')}':fontsdir='{esc(FONTS)}'", watermark_filter(b.watermark_text, b.watermark_opacity, v.height) if d["logo"] else "", f"fade=t=out:st={max(0, B - A - .8):.3f}:d=0.8"]
        ra = tmp / "phim.mp4"
        enc.run(["-f", "concat", "-safe", 0, "-i", tmp / "ds.txt", "-ss", f"{A:.4f}", "-t", f"{B - A:.4f}", "-i", sound, "-i", srt, "-vf", ",".join(x for x in vf if x), "-map", "0:v", "-map", "1:a", *(["-map", "2"] if subs else []),
             "-frames:v", sum(s["b"] - s["a"] for s in S), "-vsync", "passthrough",                 # nối bằng concat hay dư 1–2 khung: đánh số lại cho đúng mốc
             enc.H264(v.crf if kind == "video" else 26, v.preset), "-c:a", "aac", "-b:a", "192k", "-ar", 48000,
             *(["-c:s", "mov_text", "-metadata:s:s:0", "language=vie", "-disposition:s:0", "0"] if subs else []), "-movflags", "+faststart", ra])
        if kind == "thu":
            ra.replace(out / "xem_thu.mp4"); return {"file": "ban_xuat/xem_thu.mp4", "bad": bad}
        step(92, "Đo chất lượng")
        from ..story.studio import measure
        said = [o for o in O if o.get("t") and A <= o["s"] < B]; diem = [store.current(o["id"]).get("diem", 0) for o in said]
        black = side.submit(_black, ra)
        do = measure(ra, [Cue(a, b, t) for a, b, t in subs], B - A, diem or [1.0], 3, [o["v"] - A for o in said])
        dark, no = black.result(), [k for k in {s["nguon"] for s in S} if not d["nguon"][k].get("ghi") and not d["nguon"][k].get("khong_ghi")]
        row = lambda ten, ok, val, can, cho=(): {"ten": ten, "ok": ok, "gia_tri": val, "can": can, **({"cho": [[round(t, 2), s] for t, s in cho][:50]} if not ok and cho else {})}; at = {o["id"]: o["s"] - A for o in O if A <= o["s"] < B}
        must = [x for x in bad if not x.get("nhe")]                            # đứng hình ở cuối nguồn có thể là cố ý: chỉ nhắc
        dark = [x for x in dark if float(x) < B - A - 1.2]                     # tối dần ở cuối phim là cố ý
        do += [row("Khung đen", not dark, ", ".join(dark) + " giây" if dark else "không có", "không có", [[float(x), "khung đen"] for x in dark]), row("Dòng nguồn", not no, f"{len(no)} nguồn chưa ghi" if no else "đủ", "mọi nguồn", [[s["a"] / fps - A, d["nguon"][s["nguon"]].get("ten") or s["nguon"]] for s in {s["nguon"]: s for s in reversed(S) if s["nguon"] in no}.values()]),
               row("Hình và chữ gắn đúng chỗ", not must, f"{len(must)} chỗ cần sửa" if must else "đủ", "không còn lỗi", [[at[x["id"]], x["msg"]] for x in must if x["id"] in at])]
        seen: dict[int, float] = {}
        for o in O:
            if A <= o["s"] < B:
                seen.setdefault(o["ch"], o["s"] - A)
        names = store.chapters(store.lines())
        return {**release.add(store.root, name or store.title, ra, srt, {"loai": kind, "ca_phim": chs is None, "chuong": list(seen), "moc": [[round(t, 2), d["chuong"].get(c, {}).get("ten") or names.get(c, "")] for c, t in seen.items()],
                                                                       "giay": round(B - A, 1), "do": do, "ai": {"anh": False, "nhac": any(Path(x["file"]).name.startswith("tao_") for x in d["nhac"].values())}}), "bad": bad}


def run_footage(proj, stages=None) -> dict:
    """vf run <project.yaml> với type: footage."""
    import typer
    last = [""]
    def say(done, total, msg):
        if msg.split(" ")[0] != last[0]:
            last[0] = msg.split(" ")[0]; typer.echo(f"{done:3d}%  {msg}", err=True)
    return export(Store(proj.root), say=say)
