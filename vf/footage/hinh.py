"""Cắt từng cảnh từ phim nguồn hoặc ảnh, đúng số khung; mỗi cảnh một file trong kho tư liệu."""
from __future__ import annotations
import functools, re, subprocess, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from ..core.kho import Kho, key
from ..core.ffmpeg import FFmpegError, duration
from ..core.video import enc
from .phim import IMAGE


def _probe(f: Path, what: str) -> list[str]:
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", *(["-count_packets"] if "packets" in what else []), "-show_entries", f"stream={what}", "-of", "csv=p=0", str(f)],
                       capture_output=True, text=True)
    return [x for x in p.stdout.strip().split("\n")[0].split(",") if x]


@functools.lru_cache(4096)
def _info(f: str, _mtime: int, _size: int) -> tuple[int, int, float]:
    w, h = [int(x) for x in _probe(Path(f), "width,height")[:2]]
    return w, h, 0.0 if Path(f).suffix.lower() in IMAGE else duration(f)


def info(f: Path) -> tuple[int, int, float]:
    """(rộng, cao, dài); nhớ trong tiến trình để giao diện không đo lại mỗi lần."""
    st = f.stat()
    return _info(str(f), st.st_mtime_ns, st.st_size)


def cut_points(film, cache: Kho, measure: bool = True):
    """Giây các chỗ phim nguồn chuyển cảnh, đo một lần rồi nhớ. Chỗ chuyển mờ máy không thấy: thêm tay vào diem_cat."""
    def cuts(k: str) -> list[float]:
        n = film.d["nguon"][k]
        if n.get("diem_cat"):
            return n["diem_cat"]
        f = film.path(n["file"])
        if not f.exists() or f.suffix.lower() in IMAGE:
            return []
        st = f.stat(); c = key("diemcat", str(f), st.st_mtime_ns, st.st_size); got = cache.text("diemcat", c)
        if got is None:
            if not measure:                                          # giao diện: không bắt người dùng đợi quét cả phim
                return []
            p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(f), "-an", "-vf", "scale=320:-2,select='gt(scene,0.3)',showinfo", "-f", "null", "-"], capture_output=True, text=True)
            got = cache.put_text("diemcat", c, "0 " + " ".join(re.findall(r"pts_time:([\d.]+)", p.stderr)), f.name)
        return [float(x) for x in got.split()]
    return cuts


def source(film, s: dict) -> tuple[Path, dict, float]:
    """(file, nguồn, giây bắt đầu); nguồn đã mất thì dùng cảnh cắt sẵn (san) nếu có."""
    if s.get("file"):                                                # đồ hoạ mẫu đã dựng sẵn cho cảnh này
        return s["file"], {}, s["ss"]
    n = film.d["nguon"].get(s["nguon"]) or {}; f = film.path(n.get("file") or "khong_co"); san = film.path(s["san"]) if s.get("san") else None
    if f.is_file():
        return f, n, s["ss"]
    if san and san.is_file():
        return san, {}, 0.0
    raise FileNotFoundError(f"Câu {s['id']}: thiếu file hình {Path(n.get('file') or s['nguon']).name}")


def check(film, S: list[dict], fps: int) -> list[dict]:
    """Cảnh thiếu file, hoặc nguồn ngắn hơn cảnh (khung cuối sẽ bị đứng)."""
    bad = []
    for s in S:
        if "canh" in (film.d["nguon"].get(s["nguon"]) or {}):
            continue
        try:
            f, _, ss = source(film, s)
        except FileNotFoundError as e:
            bad.append({"id": s["id"], "msg": str(e), "nang": True}); continue
        if f.suffix.lower() in IMAGE:
            continue
        lack = ss + (s["b"] - s["a"]) / fps * s["toc"] - info(f)[2]
        if lack > .5:
            bad.append({"id": s["id"], "msg": f"{f.name} hết sớm {lack:.1f} giây, hình cuối sẽ đứng yên", "nhe": True})
    return bad


def _filter(img: bool, w: int, h: int, cat: str, blur: bool, W: int, H: int, fps: int, n: int, toc: float) -> str:
    c = f"crop={cat}," if cat else ""; k = 2 if img else 1; X, Y = W * k, H * k
    pre = f"[0:v]{c}" + ("" if img else f"setpts=(PTS-STARTPTS)/{toc},fps={fps},")
    if blur or w / h > 1.7:
        f = pre + f"scale={X}:{Y}:force_original_aspect_ratio=increase:flags=lanczos,crop={X}:{Y}" + (f",gblur=sigma={7 * Y / 1080:.1f}" if blur else "") + "[v]"
    else:                                                            # hình vuông/dọc: đặt giữa, nền là chính nó làm mờ
        b = max(2, round(6 * Y / 1080 / 2) * 2); fg = round(Y * 1000 / 1080 / 2) * 2; fit = f"scale='min({X - 4 * b},iw*{fg}/ih)':-2:flags=lanczos"
        f = pre + (f"split[a][b];[a]scale=480:270:force_original_aspect_ratio=increase,crop=480:270,gblur=14,eq=brightness=-.16:saturation=.6,scale={X}:{Y}[a1];"
                   f"[b]{fit},pad=iw+{2 * b}:ih+{2 * b}:{b}:{b}:0xf3ead6[b1];[a1][b1]overlay=(W-w)/2:(H-h)/2[v]")
    move = f"zoompan=z='1+0.06*on/{n}':d={n}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={W}x{H}:fps={fps}" if img else f"tpad=stop_mode=clone:stop_duration={n / fps + 1:.2f}"
    return f"{f};[v]{move},setsar=1,format=yuv420p[o]"


def render(film, S: list[dict], v, cache: Kho, say=lambda **k: None) -> list[Path]:
    """Mỗi cảnh ra đúng b - a khung."""
    loi = {x["id"]: x.get("t") or "" for x in film.store.lines()}
    def one(s: dict) -> Path:
        f, src, ss = source(film, s); n, cat, img = s["b"] - s["a"], (s.get("cat") or src.get("cat", "")) if src else "", f.suffix.lower() in IMAGE
        st = f.stat(); toc = s["toc"] if src else 1.0
        k = key("canh", str(f), st.st_mtime_ns, st.st_size, ss, n, cat, toc, s["mo"], v.width, v.height, v.fps, v.crf, s.get("khung")); out = cache.path("canh", k, "mp4")
        if cache.has("canh", k, "mp4"):
            return out
        w, h = [int(x) for x in cat.split(":")[:2]] if cat else [int(x) for x in _probe(f, "width,height")[:2]]
        fc, lop, ds = _filter(img, w, h, cat, s["mo"], v.width, v.height, v.fps, n, toc), [], None
        out.parent.mkdir(parents=True, exist_ok=True)
        if s.get("khung"):                                           # lớp đồ hoạ trong suốt đặt trên phim
            ds = out.with_name(f".tam_{k}_{threading.get_ident()}.txt"); q = [f"file '{x}'\n" for x in s["khung"]]
            ds.write_text("".join(f"{x}duration {1 / v.fps:.8f}\n" for x in q) + q[-1], encoding="utf-8"); lop = ["-f", "concat", "-safe", 0, "-i", ds]
            fc = fc[:-3] + f"[o0];[1:v]fps={v.fps}" + (f",scale={v.width}:{v.height}" if v.width != 1920 else "") + ",format=yuva420p[l];[o0][l]overlay=0:0:format=yuv420,format=yuv420p[o]"
        ten = (film.d["nguon"].get(s["nguon"]) or {}).get("ten") or s["nguon"]
        try:
            with cache.make("canh", k, "mp4", " · ".join(x for x in (ten, src.get("ghi", ""), loi.get(s["id"], "")) if x), cau=s["id"], tu_giay=round(ss, 2), tep_goc=f.name) as tmp:
                enc.run([*(["-threads", 2] if not img else []), *([] if img else ["-ss", ss]), "-i", f, *lop, "-filter_complex", fc, "-map", "[o]", "-an",
                     "-frames:v", n, enc.H264(17, "fast", 3), "-r", v.fps, "-video_track_timescale", 12288, tmp])
                got = _probe(tmp, "nb_read_packets")
                if got != [str(n)]:
                    raise FFmpegError(f"Câu {s['id']}: cắt được {got} khung, cần {n}")
        finally:
            if ds:
                ds.unlink(missing_ok=True)
        return out
    out = []
    with ThreadPoolExecutor(12 if enc.gpu() else 5) as ex:
        for i, p in enumerate(ex.map(one, S)):
            out.append(p); say(done=i + 1, total=len(S), msg="Cắt cảnh")
    return out
