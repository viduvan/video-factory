"""Gemini TTS via google-genai (needs GEMINI_API_KEY). Engine choice is still open; this is a ready adapter."""
from __future__ import annotations
import os, wave
from pathlib import Path
from ..base import TTSProvider, TTSRequest, register


@register
class GeminiTTS(TTSProvider):
    name = "gemini"
    sample_rate = 24000

    def __init__(self, model: str | None = None):
        self.model = model or os.environ.get("VF_GEMINI_TTS_MODEL", "gemini-2.5-flash-preview-tts")

    def cache_salt(self) -> str:
        return f"gemini:{self.model}"

    def synthesize(self, req: TTSRequest, out_wav: Path) -> None:
        try:
            from google import genai
            from google.genai import types
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("pip install 'video-factory[gemini]'") from e
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        prompt = f"{req.style}:\n{req.text}" if req.style else req.text
        resp = client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=types.GenerateContentConfig(
                response_modalities=["AUDIO"],
                speech_config=types.SpeechConfig(
                    voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=req.voice))),
            ),
        )
        pcm = resp.candidates[0].content.parts[0].inline_data.data
        with wave.open(str(out_wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(self.sample_rate)
            w.writeframes(pcm)
