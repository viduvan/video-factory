"""Offline engine for tests/dry-runs: speech-like tone whose length ~ text length."""
from __future__ import annotations
import wave
import numpy as np
from pathlib import Path
from ..base import TTSProvider, TTSRequest, register


@register
class DummyTTS(TTSProvider):
    name = "dummy"
    sample_rate = 24000
    chars_per_sec = 14.0

    def synthesize(self, req: TTSRequest, out_wav: Path) -> None:
        dur = max(0.4, len(req.text) / (self.chars_per_sec * req.speed))
        n = int(dur * self.sample_rate)
        t = np.arange(n) / self.sample_rate
        f0 = 120 + (hash(req.voice) % 80)
        sig = 0.25 * np.sin(2 * np.pi * f0 * t) * (0.6 + 0.4 * np.sin(2 * np.pi * 3.1 * t) ** 2)
        env = np.minimum(1, np.minimum(t / 0.05, (dur - t) / 0.05))
        pcm = (sig * env * 32767).astype("<i2")
        with wave.open(str(out_wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(self.sample_rate)
            w.writeframes(pcm.tobytes())
