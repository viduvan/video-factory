"""Video building blocks: normalize, loop (stream-copy), ken burns, xfade chain, mux, burn subs."""
from __future__ import annotations
import random
from glob import glob
from pathlib import Path
from ..kho import Kho, key
from ..ffmpeg import run, duration, has_audio
from ..log import get
from . import enc
from .brand import watermark_filter

log = get("vf.video")


def _enc(v):
    """Cho các đoạn ngắn sẽ được nối bằng "-c copy": mọi đoạn phải cùng một bộ nén nên luôn là libx264."""
    return ["-c:v", "libx264", "-crf", str(v.crf), "-preset", v.preset, "-pix_fmt", "yuv420p"]


def normalize(src: str | Path, vcfg, cache: Kho, wm: str = "", keep_audio: bool = False) -> Path:
    """Scale/pad to target WxH@fps (+ optional watermark). Cached; identical codec params -> concat-safe."""
    st = Path(src).stat()
    k = key("norm", str(src), st.st_size, st.st_mtime, vcfg.width, vcfg.height, vcfg.fps, vcfg.crf, wm, keep_audio)
    out = cache.path("norm", k, "mp4")
    if cache.has("norm", k, "mp4"):
        return out
    vf = (f"scale={vcfg.width}:{vcfg.height}:force_original_aspect_ratio=decrease,"
          f"pad={vcfg.width}:{vcfg.height}:(ow-iw)/2:(oh-ih)/2,fps={vcfg.fps},setsar=1")
    if wm:
        vf += "," + wm
    audio = ["-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2"] if keep_audio and has_audio(src) else ["-an"]
    with cache.make("norm", k, "mp4", Path(src).name) as tmp:
        run(["-i", src, "-vf", vf] + _enc(vcfg) + audio + ["-video_track_timescale", "90000", tmp])
    return out


def color_clip(vcfg, cache: Kho, seconds: float = 60, color: str = "0x1a1410", wm: str = "") -> Path:
    k = key("color", vcfg.width, vcfg.height, vcfg.fps, color, seconds, wm)
    out = cache.path("norm", k, "mp4")
    if not cache.has("norm", k, "mp4"):
        vf = f"vignette" + ("," + wm if wm else "")
        with cache.make("norm", k, "mp4", f"nền màu {color}") as tmp:
            run(["-f", "lavfi", "-i", f"color=c={color}:s={vcfg.width}x{vcfg.height}:r={vcfg.fps}:d={seconds}",
                 "-vf", vf, "-tune", "stillimage"] + _enc(vcfg) + ["-video_track_timescale", "90000", tmp])
    return out


def kenburns_clip(image: str | Path, vcfg, cache: Kho, seconds: float = 12, wm: str = "", seed: int = 0) -> Path:
    k = key("kb", str(image), Path(image).stat().st_mtime, vcfg.width, vcfg.height, vcfg.fps, seconds, wm, seed)
    out = cache.path("norm", k, "mp4")
    if cache.has("norm", k, "mp4"):
        return out
    n = int(seconds * vcfg.fps)
    zin = random.Random(seed).random() < 0.5
    z = "min(zoom+0.0006,1.15)" if zin else "if(eq(on,0),1.15,max(zoom-0.0006,1.0))"
    vf = (f"scale={vcfg.width*2}:{vcfg.height*2}:force_original_aspect_ratio=increase,crop={vcfg.width*2}:{vcfg.height*2},"
          f"zoompan=z='{z}':d={n}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={vcfg.width}x{vcfg.height}:fps={vcfg.fps},setsar=1")
    if wm:
        vf += "," + wm
    with cache.make("norm", k, "mp4", Path(image).name) as tmp:
        run(["-loop", "1", "-i", image, "-vf", vf, "-t", seconds] + _enc(vcfg) + ["-video_track_timescale", "90000", tmp])
    return out


def loop_to_length(clips: list[Path], total: float, out: Path, seed: int = 0) -> Path:
    """Concat demuxer + stream copy: hours of video in seconds of CPU."""
    rnd = random.Random(seed)
    lst, acc, last = [], 0.0, None
    durs = {c: duration(c) for c in clips}
    while acc < total:
        c = rnd.choice([x for x in clips if x != last] or clips)
        lst.append(c); acc += durs[c]; last = c
    listfile = out.with_suffix(".txt")
    listfile.write_text("".join(f"file '{Path(c).resolve()}'\n" for c in lst))
    run(["-f", "concat", "-safe", "0", "-i", listfile, "-t", f"{total:.3f}", "-c", "copy", out])
    return out


def concat(parts: list[Path], out: Path) -> Path:
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{Path(c).resolve()}'\n" for c in parts))
    run(["-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out])
    return out


def mux(video: Path, audio: Path, out: Path, srt: Path | None = None, lang: str = "vie", copy_audio: bool = False) -> Path:
    """Length = audio length (video is made slightly longer and cut here)."""
    args = ["-i", video, "-i", audio]
    maps = ["-map", "0:v", "-map", "1:a"]
    if srt:
        args += ["-i", srt]; maps += ["-map", "2:s", "-c:s", "mov_text", "-metadata:s:s:0", f"language={lang}"]
    run(args + maps + ["-c:v", "copy"] + (["-c:a", "copy"] if copy_audio else ["-c:a", "aac", "-b:a", "192k"]) + ["-t", f"{duration(audio):.3f}", out])
    return out


def burn_subs(video: Path, ass: Path, out: Path, vcfg) -> Path:
    enc.run(["-i", video, "-vf", f"ass={ass}", "-c:a", "copy", enc.H264(vcfg.crf, vcfg.preset), out])
    return out


def xfade_chain(items: list[tuple[Path, float, str, float]], out: Path, vcfg, fade_in=0.6, fade_out=1.2):
    """items: (normalized clip with audio, duration, transition-into-this, trans_dur). Returns scene start times."""
    starts = [0.0]
    for i in range(1, len(items)):
        starts.append(starts[-1] + items[i - 1][1] - items[i][3])
    total = starts[-1] + items[-1][1]
    inp, fc = [], []
    for i, (p, d, _, _) in enumerate(items):
        inp += ["-i", p]
        a = f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo[a{i}]" if has_audio(p) else \
            f"anullsrc=r=48000:cl=stereo,atrim=0:{d}[a{i}]"
        fc.append(f"[{i}:v]settb=1/{vcfg.fps},fps={vcfg.fps},format=yuv420p[v{i}];{a}")
    pv, pa = "v0", "a0"
    for i in range(1, len(items)):
        _, _, tr, td = items[i]
        fc.append(f"[{pv}][v{i}]xfade=transition={tr}:duration={td}:offset={starts[i]:.3f}[x{i}]")
        fc.append(f"[{pa}][a{i}]acrossfade=d={td}:c1=tri:c2=tri[y{i}]")
        pv, pa = f"x{i}", f"y{i}"
    fc.append(f"[{pv}]fade=t=in:st=0:d={fade_in},fade=t=out:st={total - fade_out:.2f}:d={fade_out}[vo]")
    enc.run(inp + ["-filter_complex", ";".join(fc), "-map", "[vo]", "-map", f"[{pa}]", enc.H264(vcfg.crf, vcfg.preset), "-c:a", "pcm_s16le", out])
    return starts, total


def pool(patterns: list[str]) -> list[str]:
    return sorted({f for p in patterns for f in glob(p)})
