"""Batch synthesis with cache, concurrency, QC and retries."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from ..cache import Cache, key
from ..ffmpeg import run, duration
from ..log import get
from ..qc import check_speech
from .base import TTSRequest, get_provider

log = get("vf.tts")


@dataclass
class Line:
    id: str
    text: str
    role: str = "narrator"
    pause_after: float = 0.35
    meta: dict = field(default_factory=dict)


@dataclass
class Rendered:
    line: Line
    wav: Path            # normalized 48k stereo, edges trimmed
    duration: float
    qc: list[str] = field(default_factory=list)


class TTSService:
    def __init__(self, tts_cfg, cache: Cache):
        self.cfg = tts_cfg
        self.cache = cache
        self._prov = {}

    def _voice(self, role: str):
        return self.cfg.cast.get(role) or self.cfg.narrator

    def _provider(self, name: str):
        if name not in self._prov:
            self._prov[name] = get_provider(name)
        return self._prov[name]

    def render_one(self, line: Line) -> Rendered:
        v = self._voice(line.role)
        prov = self._provider(v.provider)
        extra = dict(v.extra)
        extra.update({k: line.meta[k] for k in ("take", "emotion") if line.meta.get(k)})   # per-line take/emotion
        req = TTSRequest(line.text, v.voice, v.style, v.speed, extra)
        k = key(prov.cache_salt(), req.text, req.voice, req.style, req.speed, req.extra)
        out = self.cache.path("tts", k, "wav")
        issues: list[str] = []
        if not self.cache.has("tts", k, "wav"):
            for attempt in range(self.cfg.max_retries + 1):
                raw = self.cache.path("tts_raw", k, "wav")
                prov.synthesize(req, raw)
                run(["-i", raw, "-af",
                     "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                     "silenceremove=start_periods=1:start_threshold=-45dB,areverse",
                     "-ar", "48000", "-ac", "2", out])
                issues = check_speech(out, line.text)
                if not issues:
                    break
                log.warning("QC %s attempt %d: %s", line.id, attempt + 1, issues)
                out.unlink(missing_ok=True)
            else:
                prov.synthesize(req, raw)  # keep last attempt, flagged
                run(["-i", raw, "-ar", "48000", "-ac", "2", out])
        return Rendered(line, out, duration(out), issues)

    def render_all(self, lines: list[Line]) -> list[Rendered]:
        with ThreadPoolExecutor(max_workers=max(1, self.cfg.concurrency)) as ex:
            res = list(ex.map(self.render_one, lines))
        bad = [r.line.id for r in res if r.qc]
        log.info("TTS done: %d lines, %d flagged %s", len(res), len(bad), bad[:10])
        return res
