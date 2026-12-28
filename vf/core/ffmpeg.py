"""Thin, testable wrappers around ffmpeg/ffprobe."""
from __future__ import annotations
import json, shutil, subprocess
from pathlib import Path
from .log import get

log = get("vf.ffmpeg")


class FFmpegError(RuntimeError):
    pass


def require() -> None:
    for b in ("ffmpeg", "ffprobe"):
        if not shutil.which(b):
            raise FFmpegError(f"{b} not found in PATH")


def run(args: list[str], quiet: bool = True) -> None:
    cmd = ["ffmpeg", "-y", "-hide_banner"] + (["-v", "error"] if quiet else []) + [str(a) for a in args]
    log.debug(" ".join(cmd))
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise FFmpegError(p.stderr[-2000:])


def duration(path: str | Path) -> float:
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
                       capture_output=True, text=True)
    if p.returncode != 0:
        raise FFmpegError(p.stderr)
    return float(json.loads(p.stdout)["format"]["duration"])


def has_audio(path: str | Path) -> bool:
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return bool(p.stdout.strip())


def has_video(path: str | Path) -> bool:
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=index",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return bool(p.stdout.strip())
