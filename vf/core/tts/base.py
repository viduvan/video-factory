"""TTS provider interface + registry. Add an engine = add one class."""
from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class TTSRequest:
    text: str
    voice: str = "default"
    style: str = ""
    speed: float = 1.0
    extra: dict = field(default_factory=dict)
    line_id: str = ""            # not part of the cache key; used by the inbox/manual provider
    inbox: str = ""              # folder for externally made audio (not part of the cache key)


class RateLimited(RuntimeError):
    """Provider quota hit (e.g. Gemini free tier) – service falls back to the next provider."""


class NeedsInbox(RuntimeError):
    """Audio must be produced outside the pipeline (AI Studio web, by Claude/browser or by hand)."""


class TTSProvider(ABC):
    name: str = "base"
    sample_rate: int = 24000

    @abstractmethod
    def synthesize(self, req: TTSRequest, out_wav: Path) -> None:
        """Write a mono/stereo WAV file to out_wav. Raise on failure."""

    def cache_salt(self) -> str:
        """Change this when the engine/model changes so cache invalidates."""
        return self.name


_REG: dict[str, type[TTSProvider]] = {}


def register(cls: type[TTSProvider]) -> type[TTSProvider]:
    _REG[cls.name] = cls
    return cls


def get_provider(name: str, **kw) -> TTSProvider:
    if name not in _REG:
        raise KeyError(f"TTS provider '{name}' not registered. Available: {sorted(_REG)}")
    return _REG[name](**kw)


def available() -> list[str]:
    return sorted(_REG)
