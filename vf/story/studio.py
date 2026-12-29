"""Dựng video truyện từ các lượt thu đã chọn trong VF Studio: ghép giọng, nhạc, hình, đo, đánh số phiên bản.

Mọi thứ nằm trong thư mục truyện: dung.json (cài đặt), nhac/, nen/, hinh/ (ảnh theo chương), dang.json, ban_xuat/.
"""
from __future__ import annotations
import os, re, shutil, subprocess, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from .. import release
from ..core import audio as A, publish as P, qc, subs as S
from ..core.audio import Cue
from ..core import kho
from ..core.kho import Kho, key
from ..core.ffmpeg import duration, run
from ..core.video import render as R
from ..core.video.brand import watermark_filter
from ..voice import files as F
from ..voice.store import PASS, Store
from .ingest import CUE_TAG

SR = 48000
AUDIO = {".wav", ".mp3", ".m4a", ".ogg", ".flac"}
VIDEO = {".mp4", ".mov", ".mkv", ".webm"}
IMAGE = {".jpg", ".jpeg", ".png", ".webp"}
MAX_PAUSE = 3.5          # dưới ngưỡng "không lặng > 4 giây"
KB_S = 40                # một vòng phóng to – thu nhỏ của ảnh; lặp lại không bị giật


# ---------- cài đặt ----------
def settings(store: Store) -> dict:
    m = store.proj.music
    d = {"nen": {"kieu": "mau", "mau": "#1a1410", "files": []}, "nhac": {"bat": True, "files": [], "gain": m.gain_db, "duck": m.duck_db}}
    got = F.read_json(store.root / "dung.json", {})
    return {k: {**v, **got.get(k, {})} for k, v in d.items()}


def assets(store: Store) -> dict:
    ls = lambda d, ext: sorted(str(p.relative_to(store.root)) for p in (store.root / d).glob("*") if p.suffix.lower() in ext and p.name[0] != ".")
    return {"nhac": ls("nhac", AUDIO), "nen": ls("nen", VIDEO | IMAGE)}


def save_settings(store: Store, new: dict) -> None:
    store._writable()
    cur, have = settings(store), assets(store)
    nen, nhac = {**cur["nen"], **new.get("nen", {})}, {**cur["nhac"], **new.get("nhac", {})}
    if nen["kieu"] not in ("mau", "anh", "clip", "ve") or not re.fullmatch(r"#[0-9a-fA-F]{6}", nen["mau"]):
        raise ValueError("Kiểu nền không hợp lệ")
    if not set(nen["files"]) <= set(have["nen"]) or not set(nhac["files"]) <= set(have["nhac"]):
        raise ValueError("Có file không còn trong thư mục truyện")
    if not -40 <= float(nhac["gain"]) <= 0 or not -30 <= float(nhac["duck"]) <= 0:
        raise ValueError("Mức nhạc không hợp lệ")
    keep = lambda d, *k: {x: d[x] for x in k}
    with F.lock(store.root):
        F.write_json(store.root / "dung.json", {"nen": keep(nen, "kieu", "mau", "files"), "nhac": keep(nhac, "bat", "files", "gain", "duck")}, backup_in=store.root)


def set_preset(store: Store, name: str) -> None:
    from .presets import list_presets
    store._writable()
    if name not in list_presets():
        raise ValueError("Không có kiểu truyện này")
    p = store.root / "project.yaml"; s = p.read_text(encoding="utf-8")
    new, n = re.subn(r"^(\s+preset:\s*)[^\s#]+", rf"\g<1>{name}", s, count=1, flags=re.M)
    if not n:
        new, n = re.subn(r"^story:[ \t]*\n", f"story:\n  preset: {name}\n", s, count=1, flags=re.M)
    if not n:
        raise ValueError("Không tìm thấy phần story trong project.yaml")
    F.write_text(p, new, backup_in=store.root)


# ---------- ảnh theo chương ----------
def pictures(store: Store) -> dict:
    """{"style", "ch": {"0": {title, prompt, seed, file}}}; bỏ mục không còn khớp tên chương."""
    d = F.read_json(store.root / "hinh/canh.json", {"style": store.proj.story.image_style, "ch": {}})
    names = store.chapters(store.lines())
    d["ch"] = {k: v for k, v in d["ch"].items() if names.get(int(k)) == v["title"]}
    return d


def save_picture(store: Store, ch: int, **kw) -> None:
    store._writable()
    names = store.chapters(store.lines())
    if ch not in names:
        raise ValueError("Không có chương này")
    with F.lock(store.root):
        d = pictures(store)
        d["ch"][str(ch)] = {"prompt": "", "seed": 0, "file": "", **d["ch"].get(str(ch), {}), **kw, "title": names[ch]}
        F.write_json(store.root / "hinh/canh.json", d, backup_in=store.root)


def save_style(store: Store, style: str) -> None:
    store._writable()
    with F.lock(store.root):
        F.write_json(store.root / "hinh/canh.json", {**pictures(store), "style": style.strip()[:400]}, backup_in=store.root)


# ---------- âm thanh ----------
def _load(wav: Path) -> np.ndarray:
    import soundfile as sf
    a, sr = sf.read(str(wav), dtype="float32", always_2d=True)
    return a.mean(1) if sr == SR else qc.read_mono(wav, SR)


def _level(a: np.ndarray, lufs: float) -> np.ndarray:
    import pyloudnorm as pl
    if len(a) < 0.45 * SR:
        return a
    now = pl.Meter(SR).integrated_loudness(a)
    if not np.isfinite(now):
        return a
    g = 10 ** (float(np.clip(lufs - now, -20, 20)) / 20)
    peak = float(np.abs(a).max()) * g
    return a * g * min(1.0, 0.9 / max(peak, 1e-9))


def _trim(a: np.ndarray) -> np.ndarray:
    loud = np.flatnonzero(np.abs(a) > 10 ** (-45 / 20)); pad = int(0.03 * SR)
    return a[max(0, loud[0] - pad):loud[-1] + pad] if len(loud) else a


def join_voice(items: list[tuple[dict, float]], root: Path, out: Path, speed: float = 1.0, lead: float = 0.8, tail: float = 2.5) -> tuple[list[Cue], float]:
    """Ghi thẳng ra đĩa từng câu (truyện nhiều giờ không nằm hết trong RAM); mỗi giọng được đưa về cùng độ to."""
    import soundfile as sf
    raw = out.with_name("giong_goc.wav"); cues, n = [], 0
    with sf.SoundFile(str(raw), "w", SR, 1, "PCM_16") as w:
        def put(a):
            nonlocal n
            w.write(a); n += len(a)
        hush = lambda s: put(np.zeros(int(s * SR), "float32"))
        hush(lead)
        for x, pause in items:
            a = _level(_trim(_load(root / "giong/cau" / f"{x['id']}.wav")), -19); s = n
            put(a)
            cues.append(Cue(s / SR / speed, n / SR / speed, CUE_TAG.sub("", x["t"]).strip(), "Narr" if x["role"] == "narrator" else "Dial", x["role"], x["id"]))
            if x is not items[-1][0]:                                # sau câu cuối chỉ có đuôi phim, không cộng thêm nghỉ chương
                hush(min(pause, MAX_PAUSE * speed))
        hush(min(tail, 3.2 * speed))                                 # đọc chậm thì đoạn đuôi cũng giãn ra: giữ dưới ngưỡng lặng
    if speed != 1.0:
        run(["-i", raw, "-af", f"atempo={speed}", "-c:a", "pcm_s16le", out]); raw.unlink()
    else:
        raw.replace(out)
    return cues, n / SR / speed


def music_bed(files: list[Path], total: float, out: Path, xf: float = 4.0) -> None:
    """Nối vòng các bản nhạc, chuyển mềm; ghi theo dòng nên dài mấy giờ cũng được."""
    import soundfile as sf
    def load(f):
        p = subprocess.run(["ffmpeg", "-v", "error", "-t", "600", "-i", str(f), "-vn", "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
        a = np.frombuffer(p.stdout, "<f4").reshape(-1, 2)
        if len(a) < 2 * SR:
            raise ValueError(f"Bản nhạc {Path(f).name} quá ngắn hoặc không đọc được")
        import pyloudnorm as pl
        now = pl.Meter(SR).integrated_loudness(a)
        return a * (10 ** ((-14 - now) / 20) if np.isfinite(now) else 1)
    need, done, prev, k, keep = int(total * SR), 0, None, 0, {}
    fade = int(min(4.0, total / 4) * SR)
    with sf.SoundFile(str(out), "w", SR, 2, "PCM_16") as w:
        def put(a):
            nonlocal done
            a = a[:need - done]
            if not len(a):
                return
            i = np.arange(done, done + len(a)); env = np.minimum(1, np.minimum(i / SR, (need - i) / fade))
            w.write(np.clip(a * env[:, None], -1, 1)); done += len(a)
        while done < need:
            f = files[k % len(files)]; k += 1
            if f not in keep:
                if len(keep) >= 3:
                    keep.pop(next(iter(keep)))
                keep[f] = load(f)
            a = keep[f]; x = min(int(xf * SR), len(a) // 3)
            if prev is not None:
                x = min(x, len(prev)); put(prev[:-x]) if len(prev) > x else None
                u = np.linspace(0, 1, x)[:, None]; put(prev[-x:] * np.cos(u * np.pi / 2) + a[:x] * np.sin(u * np.pi / 2)); a = a[x:]
            x = min(int(xf * SR), len(a) // 3)
            put(a[:-x]); prev = a[-x:]


# ---------- hình ----------
def loop_picture(image: Path, vcfg, cache: Kho, wm: str) -> Path:
    """Ảnh phóng vào rồi lùi ra đúng một vòng KB_S giây."""
    st = image.stat(); k = key("vong", str(image), st.st_mtime_ns, vcfg.width, vcfg.height, vcfg.fps, vcfg.crf, wm)
    out = cache.path("norm", k, "mp4")
    if cache.has("norm", k, "mp4"):
        return out
    n, w, h = KB_S * vcfg.fps, vcfg.width, vcfg.height
    vf = (f"scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase,crop={w * 2}:{h * 2},"
          f"zoompan=z='1.06-0.06*cos(2*PI*on/{n})':d={n}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={w}x{h}:fps={vcfg.fps},setsar=1" + ("," + wm if wm else ""))
    with cache.make("norm", k, "mp4", image.name) as tmp:
        run(["-i", image, "-vf", vf, "-frames:v", n] + R._enc(vcfg) + ["-video_track_timescale", "90000", tmp])
    return out


def background(store: Store, cfg: dict, starts: dict[int, float], total: float, vcfg, cache: Kho, tmp: Path) -> Path:
    b = store.proj.brand; wm = watermark_filter(b.watermark_text, b.watermark_opacity, vcfg.height)
    files = [store.root / f for f in cfg["files"]]
    if cfg["kieu"] == "ve":
        pic = pictures(store)["ch"]
        lack = [c for c in starts if not (pic.get(str(c), {}).get("file") and (store.root / pic[str(c)]["file"]).exists())]
        if lack:
            raise ValueError(f"{len(lack)} chương chưa có ảnh. Hãy vẽ ở bước Hình & nhạc")
        with ThreadPoolExecutor(3) as ex:
            loops = list(ex.map(lambda c: loop_picture(store.root / pic[str(c)]["file"], vcfg, cache, wm), starts))
        cut = [0.0] + list(starts.values())[1:] + [total]
        fr = [round(t * vcfg.fps) for t in cut]              # cắt theo số khung nguyên để không lệch dần
        parts = [R.loop_to_length([c], max(1, b1 - a1) / vcfg.fps, tmp / f"ch{i:04d}.mp4") for i, (c, a1, b1) in enumerate(zip(loops, fr, fr[1:]))]
        return R.concat(parts, tmp / "nen.mp4")
    if cfg["kieu"] in ("anh", "clip"):
        want = IMAGE if cfg["kieu"] == "anh" else VIDEO
        files = [f for f in files if f.suffix.lower() in want and f.exists()]
        if not files:
            raise ValueError("Chưa chọn ảnh nền" if cfg["kieu"] == "anh" else "Chưa chọn clip nền")
        make = (lambda f: loop_picture(f, vcfg, cache, wm)) if cfg["kieu"] == "anh" else (lambda f: R.normalize(f, vcfg, cache, wm))
        with ThreadPoolExecutor(3) as ex:
            clips = list(ex.map(make, files))
    else:
        clips = [R.color_clip(vcfg, cache, 60, "0x" + cfg["mau"][1:], wm)]
    return R.loop_to_length(clips, total, tmp / "nen.mp4")


# ---------- đo ----------
def measure(media: Path, cues: list[Cue], voice_s: float, diem: list[float], lang: float = 4, luc: list[float] | None = None) -> list[dict]:
    """luc: giây bắt đầu của từng câu trong diem. Mục chưa đạt có "cho": [[giây, điều cần xem]] để bấm vào là tới chỗ đó."""
    from ..review import _ebur, _silences
    e, quiet = _ebur(media), _silences(media, -50, 1.5); hush = max([b - a for a, b in quiet], default=0.0)
    chong = [[b.start, b.text[:60]] for a, b in zip(cues, cues[1:]) if a.end > b.start + 0.01]; over = len(chong)
    gap, low = abs(duration(media) - voice_s), sum(d < PASS for d in diem)
    I, tp = e["integrated_lufs"], e["true_peak_dbfs"]
    f = lambda x, n=1: "không đo được" if x is None else f"{x:.{n}f}".replace(".", ",")
    row = lambda ten, ok, val, can, cho=(): {"ten": ten, "ok": bool(ok), "gia_tri": val, "can": can, **({"cho": [[round(max(0, t), 2), s] for t, s in cho][:50]} if not ok and cho else {})}
    thap = [[t, f"khớp {f(d, 2)}"] for t, d in zip(luc or [], diem) if d < PASS]
    return [row("Độ to", I is not None and abs(I + 16) <= 1.5, f(I) + " LUFS", "-16 ± 1,5"), row("Đỉnh âm thanh", tp is not None and tp <= -1, f(tp) + " dBFS", "≤ -1"),
            row("Khoảng lặng dài nhất", hush <= lang, f(hush) + " giây" if hush else "dưới 1,5 giây", f"≤ {lang:g} giây", [[a, f"lặng {f(b - a)} giây"] for a, b in quiet if b - a > lang]), row("Khớp lời đọc", not low, f"trung bình {f(float(np.mean(diem)), 2)}, {low} câu dưới 0,85", "mọi câu ≥ 0,85", thap),
            row("Phụ đề", not over, f"{over} chỗ chồng nhau", "không chồng", chong), row("Độ dài hình và tiếng", gap <= 1, f"lệch {f(gap, 2)} giây", "≤ 1 giây")]


# ---------- xuất ----------
def versions(store: Store) -> list[dict]:
    return release.versions(store.root)


def todo(store: Store, chs: list[int] | None = None) -> list[dict]:
    """Câu chưa sẵn sàng để xuất."""
    return [x for x in store.view()["lines"] if (chs is None or x["ch"] in chs) and x["tt"] not in ("dat", "thap", "goc")]


def quick_background(store: Store) -> dict:
    """Nền cho “Làm nhanh”: ảnh hoặc clip đang chọn nếu dùng được, còn lại là một màu. Không bao giờ chờ AI vẽ."""
    nen = settings(store)["nen"]; want = {"anh": IMAGE, "clip": VIDEO}.get(nen["kieu"], set())
    files = [f for f in nen["files"] if Path(f).suffix.lower() in want and (store.root / f).exists()]
    return {**nen, "files": files} if files else {**nen, "kieu": "mau", "files": []}


def name_for(store: Store, chs: list[int] | None) -> str:
    """Tên bản xuất khi người dùng không đặt: có ghi chương nếu không xuất cả truyện."""
    names = store.chapters(store.lines()); L = [names[c] for c in names if chs is None or c in chs]
    if len(L) in (0, len(names)):
        return store.title
    short = lambda t: re.split(r"[:.–-]", t)[0].strip() or t                          # noqa: E731
    cs = sorted(c for c in names if c in chs); run_ = cs[-1] - cs[0] == len(cs) - 1
    what = L[0] if len(L) == 1 else f"{short(L[0])} đến {short(L[-1])}" if run_ and len(L) > 2 else ", ".join(short(t) for t in L)
    return f"{store.title[:60]} – {what}"[:100]


def doubtful(store: Store, chs: list[int] | None = None) -> list[dict]:
    """Câu máy nghe thấy lệch lời mà bạn chưa nghe xác nhận hay tự chọn lượt."""
    return [x for x in store.view()["lines"] if (chs is None or x["ch"] in chs) and x["tt"] == "thap" and not x["da_nghe"] and not x["nguoi_chon"]]


def export(store: Store, chs: list[int] | None = None, name: str = "", kind: str = "video", say=lambda **k: None, nen: dict | None = None) -> dict:
    """kind: video | am_thanh | thu (xem thử 1 phút, 540p, không đánh số phiên bản). nen: dùng nền này thay cho cài đặt."""
    store._writable()
    lines, pauses = store.lines(), store.pauses(); names = store.chapters(lines)
    pick = [(x, p) for x, p in zip(lines, pauses) if chs is None or x["ch"] in chs]
    if not pick:
        raise ValueError("Chưa chọn chương nào")
    if kind == "thu":
        t, short = 0.0, []
        for x, p in pick:
            j = store.current(x["id"])
            if t >= 60 or not j:
                break
            short.append((x, p)); t += (j["dai"] + p) / store.speed()
        pick = short
        if not pick:
            raise ValueError("Chương này chưa thu câu nào")
    else:
        bad = todo(store, chs)
        if bad:
            raise ValueError(f"Còn {len(bad)} câu chưa thu hoặc cần thu lại")
    cfg, cache, total_steps = settings(store), kho.of(store.root), 5
    cfg["nen"] = nen or cfg["nen"]
    v = store.proj.video
    if kind == "thu":
        v = v.model_copy(update={"width": 960, "height": 540})
    step = lambda i, m: say(done=i, total=total_steps, msg=m)
    out = release.folder(store.root)
    with tempfile.TemporaryDirectory(dir=out, prefix=".tam_") as d:
        tmp = Path(d)
        step(0, "Ghép giọng")
        cues, total = join_voice(pick, store.root, tmp / "giong.wav", store.speed())
        step(1, "Trộn nhạc")
        bed = None
        if cfg["nhac"]["bat"] and cfg["nhac"]["files"]:
            bed = tmp / "nhac.wav"; music_bed([store.root / f for f in cfg["nhac"]["files"]], total, bed)
        mixed = A.mix_long(tmp / "giong.wav", tmp / "tron.m4a", bed, cfg["nhac"]["gain"], cfg["nhac"]["duck"], store.proj.audio.loudness_lufs)
        subs = S.no_overlap(S.split_long(cues, store.proj.subs.max_chars))
        srt = S.write_srt(subs, tmp / "phu_de.srt")
        starts: dict[int, float] = {}
        for (x, _), c in zip(pick, cues):
            starts.setdefault(x["ch"], 0.0 if not starts else c.start)
        if kind == "am_thanh":
            step(3, "Nén âm thanh"); film = tmp / "ban.m4a"
            run(["-i", mixed, "-c:a", "copy", "-movflags", "+faststart", film])
        else:
            step(2, "Dựng hình"); bg = background(store, cfg["nen"], starts, total + 1, v, cache, tmp)
            step(3, "Ghép video"); film = R.mux(bg, mixed, tmp / "ban.mp4", srt if store.proj.subs.srt else None, copy_audio=True)
        if kind == "thu":
            film.replace(out / "xem_thu.mp4")
            return {"file": "ban_xuat/xem_thu.mp4"}
        step(4, "Đo chất lượng")
        diem = [store.current(x["id"]).get("diem", 0) for x, _ in pick]
        do = measure(film, subs, total, diem, luc=[c.start for c in cues])
        return release.add(store.root, name or store.title, film, srt, {
            "loai": kind, "chuong": list(starts), "moc": [[round(t, 2), names[c]] for c, t in starts.items()], "giay": round(total, 1), "do": do,
            "ai": {"anh": cfg["nen"]["kieu"] == "ve" and kind == "video", "nhac": bool(bed) and any(Path(f).name.startswith("tao_") for f in cfg["nhac"]["files"])}})


# ---------- đăng ----------
def publish_info(store: Store) -> dict:
    p = store.proj.publish
    return {"title": p.title or store.title, "description": p.description_header, "tags": p.tags, "hashtags": p.hashtags, **F.read_json(store.root / "dang.json", {})}


def save_publish(store: Store, d: dict) -> None:
    from ..agents.story_agents import trim_tags
    keep = {**publish_info(store), **{k: v for k, v in d.items() if k in ("title", "description", "tags", "hashtags")}}
    keep["title"] = str(keep["title"]).strip()[:100]; keep["tags"] = trim_tags(keep["tags"], 40, 500)
    keep["hashtags"] = [re.sub(r"\W", "", str(h)) for h in keep["hashtags"]][:15]
    with F.lock(store.root):
        F.write_json(store.root / "dang.json", keep, backup_in=store.root)


def publish_text(store: Store, n: int) -> dict:
    v = next((x for x in versions(store) if x["n"] == n), None)
    if v is None:
        raise ValueError("Không có bản xuất này")
    d = publish_info(store); ch = P.chapters([(t, c) for t, c in v["moc"]])
    what = ["Giọng đọc"] + (["ảnh minh hoạ"] if v["ai"]["anh"] else []) + (["nhạc nền"] if v["ai"]["nhac"] else [])
    link: dict[str, str] = {}
    if store.kind == "tulieu":                                                     # ghi công mọi nguồn hình đã dùng
        for s in F.read_json(store.root / "phim.json", {}).get("nguon", {}).values():
            if s.get("ghi"):
                link.setdefault(s["ghi"], (s.get("yt") or {}).get("link", ""))
    src = "\n".join(["NGUỒN HÌNH"] + [f"{g}: {u}" if u else g for g, u in link.items()]) if link else ""
    note = (" và ".join([", ".join(what[:-1]), what[-1]]) if len(what) > 1 else what[0]) + " trong video được tạo bằng AI."
    parts = [d["description"].strip(), "\n".join(["NỘI DUNG"] + [f"{P.ts(t)} {c}" for t, c in ch]) if ch else "", src, note, " ".join("#" + h for h in d["hashtags"] if h)]
    return {"title": d["title"], "description": "\n\n".join(x for x in parts if x), "tags": ", ".join(d["tags"])}


def lock_version(store: Store, n: int) -> None:
    store._writable()
    v = next((x for x in versions(store) if x["n"] == n), None)
    if v is None:
        raise ValueError("Không có bản xuất này")
    if store.kind == "tulieu" and not v.get("ca_phim"):
        raise ValueError("Chỉ chốt được bản xuất cả phim")
    bad = [x["ten"] for x in v["do"] if not x["ok"]]
    if bad:
        raise ValueError("Bản này chưa đạt: " + ", ".join(bad))
    F.write_json(store.root / "studio.json", {**store.info, "ten": store.title, "chot": {"n": n, "luc": time.strftime("%Y-%m-%d %H:%M")}})


def _copy(a: str, b: str) -> str:
    """Phim nguồn nặng và không bao giờ bị sửa tại chỗ: nối tới cùng dữ liệu trên đĩa thay vì chép."""
    if Path(a).suffix.lower() in VIDEO:
        try:
            os.link(a, b); return b
        except OSError:                                                              # khác ổ đĩa hoặc hệ file không hỗ trợ
            pass
    return shutil.copy2(a, b)


def duplicate(store: Store) -> str:
    if store.kind == "tulieu" and not (store.root / "phim.json").exists():
        raise ValueError("Phim này làm bằng script riêng. Hãy dùng “Chuyển sang VF Studio”")
    base = store.root.name[:40] + "_ban_sao"; dst, k = store.root.with_name(base), 2
    while dst.exists():
        dst, k = store.root.with_name(f"{base}_{k}"), k + 1
    shutil.copytree(store.root, dst, copy_function=_copy, ignore=shutil.ignore_patterns("ban_xuat", ".vfui", ".vfcache", "out", "*ban_chot*", ".tam_*"))
    info = {k: v for k, v in store.info.items() if k != "chot"}
    F.write_json(dst / "studio.json", {**info, "ten": f"{store.title} (bản sao)", "loai": store.kind})
    return dst.name
