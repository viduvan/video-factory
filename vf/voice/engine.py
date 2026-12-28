"""Máy đọc (VieNeu) và máy nghe (Whisper). Engine giả dùng cho test: VF_VOICE_ENGINE=dummy."""
from __future__ import annotations
import os
from pathlib import Path


class RealEngine:
    sample_rate = 48000

    def __init__(self):
        os.environ.setdefault("HF_HUB_OFFLINE", "1")          # model đã có trên máy; không hỏi mạng mỗi lần nạp
        from ..core.asr import load_whisper
        self._w = load_whisper()
        from vieneu import Vieneu
        self._v = Vieneu()

    def read(self, text: str, voice: dict, wav: Path) -> None:
        import numpy as np, soundfile as sf
        a = np.asarray(self._v.infer(text=text, temperature=0.7, **voice), dtype="float32").ravel()
        if len(a) < self.sample_rate // 10:
            raise ValueError("máy đọc không tạo ra tiếng")
        sf.write(str(wav), a, self.sample_rate)

    def hear(self, wav: Path, expected: str) -> tuple[str, list]:
        segs = list(self._w.transcribe(str(wav), language="vi", condition_on_previous_text=False, beam_size=5, word_timestamps=True)[0])
        return "".join(s.text for s in segs).strip(), [[round(float(w.start), 2), round(float(w.end), 2), w.word] for s in segs for w in s.words or []]


class DummyEngine:
    """Tiếng bíp dài theo chữ. Câu có "[kém]" luôn bị nghe sai. VF_DUMMY_DELAY: giây chờ mỗi lượt."""
    sample_rate = 24000

    def read(self, text: str, voice: dict, wav: Path) -> None:
        import time
        from ..core.tts.base import TTSRequest, get_provider
        from ..core.tts import providers  # noqa: F401
        time.sleep(float(os.environ.get("VF_DUMMY_DELAY", "0")))
        get_provider("dummy").synthesize(TTSRequest(text, voice=str(voice)), wav)

    def hear(self, wav: Path, expected: str) -> tuple[str, list]:
        return ("zzz" if "[kém]" in expected else expected), []


def load():
    return DummyEngine() if os.environ.get("VF_VOICE_ENGINE") == "dummy" else RealEngine()
