"""VieNeu-TTS (Apache-2.0, local). Chosen as primary Northern-Vietnamese voice engine.

[Unverified] Python API names below follow the project README (`tts.infer`, `tts.save`).
If the installed version differs, adjust _load()/synthesize() only – the rest of vf is unaffected.
"""
from __future__ import annotations
import os
from pathlib import Path
from ..base import TTSProvider, TTSRequest, register
from ... import gpu

_MODEL = None


def _load():
    global _MODEL
    if _MODEL is None:
        try:
            from vieneu import Vieneu  # type: ignore
        except ImportError:
            from vieneu import VieNeuTTS as Vieneu  # type: ignore
        _MODEL = Vieneu()
    return _MODEL


def _release():
    global _MODEL
    _MODEL = None
    try:
        import torch
        torch.cuda.empty_cache()
    except Exception:
        pass


@register
class VieNeuTTS(TTSProvider):
    """voice = preset name, or path to a 3–8 s reference wav for cloning (extra.ref_text optional)."""
    name = "vieneu"
    sample_rate = 48000

    def cache_salt(self) -> str:
        return "vieneu:" + os.environ.get("VF_VIENEU_VERSION", "v3-turbo")

    def synthesize(self, req: TTSRequest, out_wav: Path) -> None:
        with gpu.slot("vieneu", _release):
            tts = _load()
            kw = {"text": req.text}
            if req.voice and req.voice != "default":
                if Path(req.voice).exists():
                    kw["ref_audio"] = req.voice
                    if req.extra.get("ref_text"):
                        kw["ref_text"] = req.extra["ref_text"]
                else:
                    kw["voice"] = req.voice
            if req.extra.get("emotion"):
                kw["emotion"] = req.extra["emotion"]
            audio = tts.infer(**kw)
            tts.save(audio, str(out_wav))
