"""Automatic quality checks (cheap, no ML by default)."""
from __future__ import annotations
import subprocess
from pathlib import Path
import numpy as np
from .ffmpeg import duration

MIN_CPS, MAX_CPS = 6.0, 30.0   # Vietnamese speech ~ 12–18 chars/sec


def read_mono(path: Path, sr: int = 16000) -> np.ndarray:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.float32)


def longest_silence(path: Path, thresh_db: float = -45, sr: int = 16000) -> float:
    a = read_mono(path, sr)
    if not len(a):
        return 0.0
    hop = sr // 50
    frames = a[: len(a) // hop * hop].reshape(-1, hop)
    db = 20 * np.log10(np.sqrt((frames ** 2).mean(1)) + 1e-9)
    best = cur = 0
    for q in db < thresh_db:
        cur = cur + 1 if q else 0
        best = max(best, cur)
    return best / 50


def median_f0(path: Path, sr: int = 16000) -> float | None:
    a = read_mono(path, sr)
    f0 = []
    for i in range(0, len(a) - 1024, 320):
        x = a[i:i + 1024]
        if np.sqrt((x ** 2).mean()) < 0.02:
            continue
        c = np.correlate(x, x, "full")[1023:]
        lo, hi = sr // 400, sr // 60
        k = lo + int(np.argmax(c[lo:hi]))
        if c[k] > 0.3 * c[0]:
            f0.append(sr / k)
    return float(np.median(f0)) if f0 else None


def check_speech(wav: Path, text: str, max_gap: float = 2.5) -> list[str]:
    issues = []
    d = duration(wav)
    cps = len(text) / max(d, 1e-3)
    if cps > MAX_CPS:
        issues.append(f"too_short({d:.1f}s for {len(text)} chars)")
    if cps < MIN_CPS and len(text) > 20:
        issues.append(f"too_long({d:.1f}s)")
    gap = longest_silence(wav)
    if gap > max_gap:
        issues.append(f"gap({gap:.1f}s)")
    return issues
