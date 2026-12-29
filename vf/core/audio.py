"""Streaming audio assembly (works for 5h+ without loading everything in RAM)."""
from __future__ import annotations
import random, re, subprocess, wave
from dataclasses import dataclass
from pathlib import Path
from glob import glob
from .ffmpeg import FFmpegError, run, duration
from .log import get

log = get("vf.audio")
SR = 48000


@dataclass
class Cue:
    start: float
    end: float
    text: str
    kind: str = "Narr"        # Narr | Dial | Txt
    role: str = "narrator"
    line_id: str = ""


def assemble(rendered, out_wav: Path, lead_in: float = 0.8, tail: float = 1.5) -> list[Cue]:
    """Concatenate rendered lines (+their pause_after) into one 48k/16-bit stereo WAV; return cues."""
    cues: list[Cue] = []
    t = 0.0
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)

        def silence(sec: float):
            nonlocal t
            n = int(sec * SR)
            w.writeframes(b"\x00\x00\x00\x00" * n)
            t += n / SR

        silence(lead_in)
        for r in rendered:
            pcm16 = out_wav.parent / f".{r.wav.stem}.s16.wav"
            run(["-i", r.wav, "-ar", SR, "-ac", 2, "-c:a", "pcm_s16le", pcm16])
            with wave.open(str(pcm16), "rb") as src:
                frames = src.readframes(src.getnframes())
                n = src.getnframes()
            pcm16.unlink(missing_ok=True)
            start = t
            w.writeframes(frames)
            t += n / SR
            cues.append(Cue(start, t, r.line.meta.get("orig", r.line.text),      # phụ đề giữ chữ gốc, không dùng chữ đã đổi cho máy đọc
                            "Narr" if r.line.role == "narrator" else "Dial",
                            r.line.role, r.line.id))
            silence(r.line.pause_after)
        silence(tail)
    log.info("assembled %d lines -> %.1f min", len(cues), t / 60)
    return cues


def build_music_bed(patterns: list[str], total: float, out: Path, seed: int = 0, crossfade: float = 3.0) -> Path | None:
    files = sorted({f for p in patterns for f in glob(p)})
    if not files:
        log.warning("music pool empty -> no music")
        return None
    rnd = random.Random(seed)
    seq, acc = [], 0.0
    while acc < total + 5:
        f = rnd.choice(files)
        seq.append(f)
        acc += max(1.0, duration(f) - crossfade)
    # chain acrossfade in groups to keep the filtergraph small
    inputs, fc, prev = [], [], None
    for i, f in enumerate(seq):
        inputs += ["-i", f]
        fc.append(f"[{i}:a]aresample={SR},aformat=channel_layouts=stereo[a{i}]")
        if prev is None:
            prev = f"a{i}"
        else:
            fc.append(f"[{prev}][a{i}]acrossfade=d={crossfade}:c1=tri:c2=tri[m{i}]")
            prev = f"m{i}"
    fc.append(f"[{prev}]atrim=0:{total:.3f},afade=t=out:st={max(0, total - 4):.3f}:d=4[out]")
    run(inputs + ["-filter_complex", ";".join(fc), "-map", "[out]", "-c:a", "pcm_s16le", out])
    return out


def mix(voice_wav: Path, out: Path, music_wav: Path | None = None, music_gain_db: float = -14,
        duck_db: float = -10, lufs: float = -16, extra_beds: list[Path] | None = None) -> Path:
    """voice + (music ducked by voice via sidechain) [+ other beds] -> loudnorm -> out (wav/m4a)."""
    inputs, fc = _bus(voice_wav, music_wav, music_gain_db, duck_db, extra_beds)
    codec = ["-c:a", "aac", "-b:a", "192k"] if out.suffix in (".m4a", ".aac") else ["-c:a", "pcm_s16le"]
    run(inputs + ["-filter_complex", f"{fc}loudnorm=I={lufs}:TP=-1.5:LRA=11[o]", "-map", "[o]", "-ar", SR] + codec + [out])
    return out


def mix_long(voice_wav: Path, out: Path, music_wav: Path | None = None, music_gain_db: float = -14, duck_db: float = -10, lufs: float = -16) -> Path:
    """Như mix() cho bản nhiều giờ mà giọng đã đều: đo độ to cả bản rồi nâng một lần và chặn đỉnh, nhanh hơn loudnorm khoảng 5 lần."""
    inputs, fc = _bus(voice_wav, music_wav, music_gain_db, duck_db)
    bus = out.with_name(f"{out.stem}_goc.flac")                       # FLAC: không vướng trần 4 GB của WAV; -6 dB để tổng không vỡ tiếng
    p = subprocess.run([str(a) for a in ["ffmpeg", "-y", "-nostdin", "-hide_banner", "-nostats", *inputs, "-filter_complex",
                        f"{fc}volume=-6dB,aformat=channel_layouts=stereo,ebur128=framelog=verbose,aresample={SR}[o]", "-map", "[o]",
                        "-c:a", "flac", "-compression_level", 0, "-sample_fmt", "s32", bus]], capture_output=True, text=True)
    if p.returncode:
        raise FFmpegError(p.stderr[-2000:])
    now = re.findall(r"I:\s+(-?[\d.]+) LUFS", p.stderr)
    gain = max(-30.0, min(30.0, lufs - float(now[-1]))) if now and float(now[-1]) > -69 else 0.0
    codec = ["-c:a", "aac", "-b:a", "192k"] if out.suffix in (".m4a", ".aac") else ["-c:a", "pcm_s16le"]
    run(["-i", bus, "-af", f"volume={gain:.2f}dB,alimiter=limit=0.8:level=false", "-ar", SR] + codec + [out])
    bus.unlink()
    return out


def _bus(voice_wav: Path, music_wav: Path | None, music_gain_db: float, duck_db: float, extra_beds: list[Path] | None = None) -> tuple[list, str]:
    """Đầu vào và đoạn đầu của filtergraph: giọng + nhạc được hạ dưới giọng; người gọi nối tiếp khâu chỉnh độ to."""
    inputs = ["-i", voice_wav]
    if music_wav is None and not extra_beds:
        fc = "[0:a]"
    else:
        parts, mixes = [], ["[v1]"]
        st = "aformat=channel_layouts=stereo"   # FFmpeg 4.4: sidechaincompress fails if the layout is left open
        parts.append(f"[0:a]{st},asplit=2[v1][vsc]")
        idx = 1
        if music_wav is not None:
            inputs += ["-i", music_wav]
            ratio = max(2, min(20, abs(duck_db) / 1.5))
            parts.append(f"[{idx}:a]volume={music_gain_db}dB,{st}[mu]")
            parts.append(f"[mu][vsc]sidechaincompress=threshold=0.02:ratio={ratio:.1f}:attack=80:release=600[duck]")
            mixes.append("[duck]")
            idx += 1
        else:
            parts.append("[vsc]anullsink")
        for b in extra_beds or []:
            inputs += ["-i", b]
            mixes.append(f"[{idx}:a]")
            idx += 1
        parts.append(f"{''.join(mixes)}amix=inputs={len(mixes)}:normalize=0:duration=first,")
        fc = ";".join(parts)
    return inputs, fc
