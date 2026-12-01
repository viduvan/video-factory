"""Microsoft Edge TTS (free, no key). Good for drafts. vi-VN voices: vi-VN-HoaiMyNeural, vi-VN-NamMinhNeural."""
from __future__ import annotations
import asyncio
from pathlib import Path
from ..base import TTSProvider, TTSRequest, register
from ...ffmpeg import run


@register
class EdgeTTS(TTSProvider):
    name = "edge"

    def synthesize(self, req: TTSRequest, out_wav: Path) -> None:
        try:
            import edge_tts
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("pip install 'video-factory[edge]'") from e
        mp3 = out_wav.with_suffix(".mp3")
        rate = f"{int((req.speed - 1) * 100):+d}%"
        asyncio.run(edge_tts.Communicate(req.text, req.voice, rate=rate).save(str(mp3)))
        run(["-i", mp3, "-ar", "24000", "-ac", "1", out_wav])
        mp3.unlink(missing_ok=True)
