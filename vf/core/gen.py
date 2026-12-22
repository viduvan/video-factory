"""Local generators: music (ACE-Step) and images (FLUX.1-schnell). Each has a 'dummy' twin for tests.

[Unverified] ACE-Step Python entry points differ between versions; the adapter tries the known v1 API
(`acestep.pipeline_ace_step.ACEStepPipeline`) and otherwise runs the command in $VF_ACESTEP_CMD, e.g.
  export VF_ACESTEP_CMD='python /path/ACE-Step-1.5/infer.py --prompt "{prompt}" --duration {seconds} --seed {seed} --out "{out}"'
"""
from __future__ import annotations
import os, shlex, subprocess, wave
from pathlib import Path
import numpy as np
from .cache import Cache, key
from . import gpu
from .ffmpeg import run
from .log import get

log = get("vf.gen")

# ---------------- music ----------------
MOOD_PROMPTS = {
    "calm": "soft ambient piano, warm pads, slow tempo, peaceful, instrumental, no vocals",
    "story": "gentle acoustic guitar and soft strings, storytelling background, instrumental, no vocals",
    "mystery": "dark ambient drones, subtle percussion, suspense, cinematic, instrumental, no vocals",
    "horror": "eerie atmospheric soundscape, low drones, tense, instrumental, no vocals",
    "kids": "light music box and marimba, playful, lullaby, instrumental, no vocals",
    "hopeful": "uplifting cinematic strings and piano, hopeful, instrumental, no vocals",
    "vietnamese": "traditional Vietnamese dan tranh and dan bau, calm, cinematic, instrumental, no vocals",
    "history": "solemn historical documentary score, dan tranh with low strings and soft taiko, slow, reflective, instrumental, no vocals",
}

_ACE = None


def _ace_release():
    global _ACE
    _ACE = None
    try:
        import torch; torch.cuda.empty_cache()
    except Exception:
        pass


def gen_music(prompt: str, seconds: float, out: Path, engine: str = "acestep", seed: int = 0) -> Path:
    if engine == "dummy":
        sr, n = 48000, int(seconds * 48000)
        t = np.arange(n) / sr
        sig = 0.15 * (np.sin(2 * np.pi * 220 * t) + 0.5 * np.sin(2 * np.pi * 277 * t)) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.1 * t))
        with wave.open(str(out), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((sig * 32767).astype("<i2").tobytes())
        return out
    with gpu.slot("acestep", _ace_release):
        cmd = os.environ.get("VF_ACESTEP_CMD")
        if cmd:
            run_cmd = cmd.format(prompt=prompt.replace('"', "'"), seconds=int(seconds), seed=seed, out=out)
            p = subprocess.run(shlex.split(run_cmd), capture_output=True, text=True)
            if p.returncode != 0:
                raise RuntimeError(f"ACE-Step failed: {p.stderr[-800:]}")
        else:
            global _ACE
            if _ACE is None:
                from acestep.pipeline_ace_step import ACEStepPipeline  # type: ignore
                _ACE = ACEStepPipeline(checkpoint_dir=os.environ.get("VF_ACESTEP_CKPT"), dtype="bfloat16")
            _ACE(prompt=prompt, lyrics="[inst]", audio_duration=float(seconds), manual_seeds=str(seed),
                 save_path=str(out))
    if not out.exists():
        raise RuntimeError("ACE-Step produced no file")
    return out


def music_tracks(mood: str, total: float, cache: Cache, engine: str, track_len: float = 150, extra: str = "") -> list[Path]:
    """Enough distinct tracks for `total` seconds (looped/crossfaded later). Cached per (mood, seed)."""
    prompt = (MOOD_PROMPTS.get(mood, mood) + (", " + extra if extra else "")).strip(", ")
    n = max(1, min(6, int(total // track_len) + 1))
    out = []
    for s in range(n):
        k = key("music", engine, prompt, track_len, s)
        p = cache.path("music", k, "wav")
        if not cache.has("music", k, "wav"):
            raw = cache.path("music_raw", k, "wav")
            gen_music(prompt, track_len, raw, engine, seed=s)
            run(["-i", raw, "-ar", 48000, "-ac", 2, p])
        out.append(p)
    log.info("music: %d track(s) for mood=%s", len(out), mood)
    return out


# ---------------- images ----------------
_FLUX = None


def _flux_release():
    global _FLUX
    _FLUX = None
    try:
        import torch; torch.cuda.empty_cache()
    except Exception:
        pass


def gen_image(prompt: str, out: Path, w: int = 1344, h: int = 768, engine: str = "flux", seed: int = 0) -> Path:
    if engine == "dummy":
        hue = (abs(hash(prompt)) % 256)
        run(["-f", "lavfi", "-i", f"gradients=s={w}x{h}:c0=0x203040:c1=0x{hue:02x}8060:seed={seed}:d=1", "-frames:v", 1, out])
        return out
    with gpu.slot("flux", _flux_release):
        global _FLUX
        import torch
        if _FLUX is None:
            from diffusers import FluxPipeline  # type: ignore
            _FLUX = FluxPipeline.from_pretrained(os.environ.get("VF_FLUX_MODEL", "black-forest-labs/FLUX.1-schnell"),
                                                 torch_dtype=torch.bfloat16)
            _FLUX.enable_model_cpu_offload()      # fits 16 GB VRAM
        img = _FLUX(prompt, height=h, width=w, num_inference_steps=4, guidance_scale=0.0,
                    generator=torch.Generator("cpu").manual_seed(seed)).images[0]
        img.save(out)
    return out


def image_cached(prompt: str, cache: Cache, engine: str, w: int, h: int, seed: int = 0) -> Path:
    k = key("img", engine, prompt, w, h, seed)
    p = cache.path("img", k, "png")
    if not cache.has("img", k, "png"):
        gen_image(prompt, p, w, h, engine, seed)
    return p
