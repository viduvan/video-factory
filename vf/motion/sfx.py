"""Procedural sound effects (original, generated with numpy – no samples, no licence issues) + event track builder."""
from __future__ import annotations
import wave
from pathlib import Path
import numpy as np

SR = 48000
KINDS = ("page", "tick", "stamp", "pen", "whoosh", "pin", "shutter", "drum", "tide", "crash")
PEAK = {"page": .45, "tick": .3, "stamp": .85, "pen": .25, "whoosh": .3, "pin": .22, "shutter": .45,
        "drum": .4, "tide": .22, "crash": .6}


def _lp(x: np.ndarray, k: int) -> np.ndarray:
    return np.convolve(x, np.ones(k) / k, mode="same") if k > 1 else x


def _t(sec: float) -> np.ndarray:
    return np.arange(int(sec * SR)) / SR


def synth(kind: str) -> np.ndarray:
    rng = np.random.default_rng(KINDS.index(kind) + 7)
    if kind == "page":                       # paper rustle: band-limited noise, two swells
        t = _t(0.5); n = rng.standard_normal(t.size)
        n = _lp(n, 3) - _lp(n, 40)
        env = np.exp(-((t - 0.12) / 0.06) ** 2) + 0.7 * np.exp(-((t - 0.3) / 0.08) ** 2)
        y = n * env * 0.5
    elif kind == "tick":                     # soft wooden tick
        t = _t(0.09); y = (np.sin(2 * np.pi * 1450 * t) * 0.6 + np.sin(2 * np.pi * 2900 * t) * 0.2) * np.exp(-t * 70) * 0.35
    elif kind == "stamp":                    # seal thump: falling sine + short noise click
        t = _t(0.4); f = 55 + 70 * np.exp(-t * 30)
        y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 14) * 0.9
        y[: int(0.015 * SR)] += rng.standard_normal(int(0.015 * SR)) * 0.35
    elif kind == "pen":                      # pen scratch: high noise, stroke-shaped amplitude
        t = _t(0.9); n = rng.standard_normal(t.size); n = _lp(n, 2) - _lp(n, 12)
        strokes = np.clip(np.sin(2 * np.pi * 5.3 * t + rng.random() * 6) * np.sin(2 * np.pi * 1.7 * t) * 1.4, 0, 1)
        y = n * strokes * np.minimum(1, (0.9 - t) * 8) * 0.22
    elif kind == "whoosh":                   # air sweep
        t = _t(0.8); n = rng.standard_normal(t.size)
        y = np.concatenate([_lp(c, k) for c, k in zip(np.array_split(n, 16), np.linspace(60, 6, 16).astype(int))])
        y = y * np.sin(np.pi * t / 0.8) ** 2 * 1.6
    elif kind == "pin":                      # map pin "plink"
        t = _t(0.3); y = (np.sin(2 * np.pi * 880 * t) + 0.5 * np.sin(2 * np.pi * 1320 * t)) * np.exp(-t * 16) * 0.22
    elif kind == "shutter":                  # camera/archive shutter: two clicks
        t = _t(0.2); y = np.zeros(t.size)
        for o in (0, int(0.085 * SR)):
            m = min(int(0.02 * SR), t.size - o); y[o:o + m] += rng.standard_normal(m) * np.exp(-np.arange(m) / SR * 220) * 0.6
    elif kind == "drum":                     # low war drum
        t = _t(1.1); n = _lp(rng.standard_normal(t.size), 24); f = 62 + 45 * np.exp(-t * 28)
        y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4.6) + n / n.std() * 0.14 * np.exp(-t * 38)
    elif kind == "tide":                     # water drawing back: slow filtered swell
        t = _t(4.0); n = rng.standard_normal(t.size); n = _lp(n, 14) - _lp(n, 220)
        y = n / n.std() * 0.3 * np.sin(np.pi * t / 4.0) ** 1.5 * (1 + 0.4 * np.sin(2 * np.pi * 0.9 * t))
    elif kind == "crash":                    # hull on stakes: wood cracks + thump + spray
        t = _t(2.2); y = np.zeros(t.size); m = int(0.12 * SR); q = np.arange(m) / SR
        for _ in range(26):
            o = int(min(1.8, abs(rng.normal(0, 0.22))) * SR)
            y[o:o + m] += (np.sin(2 * np.pi * rng.uniform(180, 1100) * q) + rng.standard_normal(m) * 0.8) * np.exp(-q * rng.uniform(40, 110)) * rng.uniform(0.2, 0.8)
        n = rng.standard_normal(t.size); n = _lp(n, 6) - _lp(n, 60)
        y += 1.1 * np.sin(2 * np.pi * np.cumsum(48 + 50 * np.exp(-t * 18)) / SR) * np.exp(-t * 5) + n / n.std() * 0.3 * np.minimum(1, t * 12) * np.exp(-t * 2.6)
    else:
        raise ValueError(kind)
    y[-64:] *= np.linspace(1, 0, 64)
    y = y / (np.abs(y).max() or 1) * PEAK[kind]
    return y.astype(np.float32)


def write_wav(path: Path, y: np.ndarray) -> Path:
    s = (np.clip(y, -1, 1) * 32767).astype("<i2")
    st = np.repeat(s[:, None], 2, axis=1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(st.tobytes())
    return path


def build_track(events: list[tuple[float, str]], total: float, out: Path, gain_db: float = -4.0) -> Path:
    buf = np.zeros(int(total * SR) + SR, np.float32)
    cache: dict[str, np.ndarray] = {}
    last: dict[str, float] = {}
    for t, k in sorted(events):
        if t - last.get(k, -9) < 0.12:        # avoid machine-gun repeats
            continue
        last[k] = t
        y = cache.setdefault(k, synth(k)); i = int(max(0, t) * SR)
        m = min(y.size, buf.size - i)
        if m > 0:
            buf[i:i + m] += y[:m]
    buf = buf[: int(total * SR)] * (10 ** (gain_db / 20))
    return write_wav(out, buf)
