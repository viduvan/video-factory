"""Gemini TTS through the Gemini API (key from Google AI Studio → 'Get API key').
Same voices/style prompts as the AI Studio 'Generate speech' page. Free tier has rate limits:
we pace requests (VF_GEMINI_MIN_INTERVAL, default 7 s) and raise RateLimited on 429 so the
service can fall back to the next engine in the chain (e.g. "gemini,vieneu").
[Unverified] model id and free-tier quotas change over time – override with VF_GEMINI_TTS_MODEL."""
from __future__ import annotations
import os, threading, time, wave
from pathlib import Path
from ..base import TTSProvider, TTSRequest, RateLimited, register

_lock = threading.Lock()
_last = [0.0]


@register
class GeminiTTS(TTSProvider):
    name = "gemini"
    sample_rate = 24000

    def __init__(self, model: str | None = None):
        self.model = model or os.environ.get("VF_GEMINI_TTS_MODEL", "gemini-3.8-flash-tts")
        self.min_interval = float(os.environ.get("VF_GEMINI_MIN_INTERVAL", "7"))

    def cache_salt(self) -> str:
        return f"gemini:{self.model}"

    def _pace(self):
        with _lock:
            wait = _last[0] + self.min_interval - time.time()
            if wait > 0:
                time.sleep(wait)
            _last[0] = time.time()

    def synthesize(self, req: TTSRequest, out_wav: Path) -> None:
        try:
            from google import genai
            from google.genai import types
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("pip install 'video-factory[gemini]'") from e
        if not os.environ.get("GEMINI_API_KEY"):
            raise RateLimited("GEMINI_API_KEY not set")
        client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
        prompt = f"{req.style}:\n{req.text}" if req.style else req.text
        self._pace()
        try:
            resp = client.models.generate_content(
                model=self.model, contents=prompt,
                config=types.GenerateContentConfig(
                    response_modalities=["AUDIO"],
                    speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
                        prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=req.voice)))))
        except Exception as e:
            msg = str(e)
            if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "quota" in msg.lower():
                raise RateLimited(msg[:200]) from e
            raise
        pcm = resp.candidates[0].content.parts[0].inline_data.data
        with wave.open(str(out_wav), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(self.sample_rate)
            w.writeframes(pcm)
