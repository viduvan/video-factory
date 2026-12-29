"""Trộn tiếng: giọng dẫn, tiếng gốc của phim, nhạc theo chương (hạ khi có giọng), tiếng động."""
from __future__ import annotations
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
from ..core.ffmpeg import FFmpegError, run
from .moc import when

SR, XF, XV = 48000, 2.5, 4                   # nhạc hai chương chồng nhau 2,5 giây; nối vòng chuyển 4 giây


def _read(f: Path, af: str = "anull", ss: float | None = None, t: float | None = None) -> np.ndarray:
    cut = ["-ss", str(ss), "-t", str(t)] if ss is not None else []
    p = subprocess.run(["ffmpeg", "-v", "error", *cut, "-i", str(f), "-vn", "-af", af, "-ar", str(SR), "-ac", "2", "-f", "f32le", "-"], capture_output=True, stdin=subprocess.DEVNULL)
    if p.returncode or not p.stdout:
        raise FFmpegError(f"Không đọc được tiếng của {Path(f).name}")
    return np.frombuffer(p.stdout, "<f4").reshape(-1, 2).copy()


def _to(w: np.ndarray, lufs: float) -> np.ndarray:
    import pyloudnorm as pl
    if len(w) < .45 * SR:
        return w
    now = pl.Meter(SR).integrated_loudness(w)
    return w * 10 ** ((lufs - now) / 20) if np.isfinite(now) else w


def mix(film, m: dict, out: Path) -> list[dict]:
    """Ghi out (wav 48 kHz, 16 bit); trả về lỗi tiếng động mất cụm từ."""
    import pyloudnorm as pl, soundfile as sf
    O, T, d, am = m["O"], m["T"], film.d, film.d["am"]; n = int(T * SR); toc = d["nhip"]["toc"] * d["nhip"]["nhanh"]; bad = []
    mixed, music = np.zeros((n, 2), "f4"), np.zeros((n, 2), "f4")
    def put(B, w, t):
        i = int(t * SR); w = w[:max(0, n - i)]; B[i:i + len(w)] += w
    def fade(w, sec):
        r = min(int(sec * SR), len(w) // 2)
        w[:r] *= np.linspace(0, 1, r)[:, None]; w[-r:] *= np.linspace(1, 0, r)[:, None]
        return w
    def voice(o):
        if o.get("goc"):
            g = d["goc"][o["id"]]; af = "highpass=f=110,lowpass=f=7500,afftdn=nr=8,acompressor=threshold=-24dB:ratio=2.5:attack=15:release=200"
            w = _read(film.path(g["tieng"])) if g.get("tieng") else _read(film.path(d["nguon"][g["nguon"]]["file"]), af, g["tu"], g["dai"])
            return fade(_to(w[:int(g["dai"] * SR)], am["goc"]), .12), o["s"]
        eq = "highpass=f=70,equalizer=f=250:t=q:w=1:g=-1.5,equalizer=f=4500:t=q:w=1.2:g=1.5"
        return _to(_read(film.root / f"giong/cau/{o['id']}.wav", f"atempo={toc},{eq}"), am["giong"]), o["v"]
    with ThreadPoolExecutor(6) as ex:
        for w, t in ex.map(voice, [o for o in O if o.get("goc") or o.get("t")]):
            put(mixed, w, t)
    start: dict[int, float] = {}
    for o in O:
        start.setdefault(o["ch"], o["s"])
    has = [c for c in sorted(start) if c in d["nhac"]]                              # chương không khai nhạc thì nhạc chương trước chạy tiếp
    src = {f: _to(_read(film.path(f)), am["nhac"]) for f in {d["nhac"][c]["file"] for c in has}}
    for c, nx in zip(has, has[1:] + [None]):
        a, b = start[c], start[nx] if nx is not None else T; full = src[d["nhac"][c]["file"]]; L, x = int((b - a + XF) * SR), XV * SR
        if len(full) < 2 * x + SR:
            raise ValueError(f"Bản nhạc {Path(d['nhac'][c]['file']).name} phải dài hơn {2 * XV + 1} giây")
        w = full[int(d["nhac"][c].get("tu", 0) * SR):][:L].copy(); w = w if len(w) > x else full[:L].copy()
        while len(w) < L:
            u = np.linspace(0, 1, x, dtype="f4")[:, None]; w[-x:] = w[-x:] * (1 - u) + full[:x] * u; w = np.vstack([w, full[x:]])
        put(music, fade(w[:L], XF), a)
    hop = SR // 100; k = np.zeros(n // hop + 1)                                       # dB hạ nhạc, 100 điểm mỗi giây, làm mềm 0,6 giây
    for o in O:
        if o.get("goc") or o.get("t"):
            k[int(o["v"] * 100):int((o["v"] + o["d"]) * 100)] = am["ha_goc"] if o.get("goc") else am["ha"]
    k = np.convolve(np.pad(k, (60, 60), "edge"), np.ones(60) / 60, "same")[60:-60]; g = (10 ** ((k + am["chung"]) / 20)).astype("f4")
    for i in range(0, n, SR * 30):                                                    # từng 30 giây để không nhân đôi RAM
        j = min(n, i + SR * 30); mixed[i:j] += music[i:j] * np.interp(np.arange(i, j) / hop, np.arange(len(g)), g).astype("f4")[:, None]
    del music
    by = {o["id"]: o for o in O}
    for e in d["hieu_ung"]:
        t = when(by[e["cau"]], e["tu"], e.get("lan", 1)) if e["cau"] in by else None
        if t is None:
            bad.append({"id": e["cau"], "msg": f"Tiếng động: không còn cụm từ “{e['tu']}”"}); continue
        put(mixed, _read(film.path(e["file"])) * 10 ** (e.get("db", 0) / 20), t + e.get("lech", 0))
    want = film.store.proj.audio.loudness_lufs; now = pl.Meter(SR).integrated_loudness(mixed)
    if not np.isfinite(now):
        raise ValueError("Phim không có tiếng")
    raw = out.with_name("tron.wav"); sf.write(str(raw), mixed, SR, subtype="FLOAT")
    run(["-i", raw, "-af", f"volume={want + .2 - now:.3f}dB,alimiter=limit=0.78:level=0:attack=4:release=80", "-ar", SR, "-c:a", "pcm_s16le", out]); raw.unlink()
    return bad
