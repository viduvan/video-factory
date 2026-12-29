"""Batch synthesis with cache, concurrency, QC and retries."""
from __future__ import annotations
import hashlib, tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from ..kho import Kho, key
from ..ffmpeg import run, duration
from ..log import get
from ..qc import check_speech
from .base import TTSRequest, get_provider, RateLimited, NeedsInbox
from .providers.inbox import inbox_file

log = get("vf.tts")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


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


class InboxPending(RuntimeError):
    def __init__(self, missing: list[str], manifest: str):
        super().__init__(f"{len(missing)} line(s) waiting for external audio – see {manifest}")
        self.missing, self.manifest = missing, manifest


class TTSService:
    def __init__(self, tts_cfg, cache: Kho, inbox: Path | str | None = None):
        self.inbox = str(inbox or "")
        self.cfg = tts_cfg
        self.cache = cache
        self._prov = {}

    def _voice(self, role: str):
        return self.cfg.cast.get(role) or self.cfg.narrator

    def _provider(self, name: str):
        if name not in self._prov:
            self._prov[name] = get_provider(name)
        return self._prov[name]

    def _synth_chain(self, req: TTSRequest, raw: Path, chain: list[str]) -> str:
        """Try engines left→right; quota/inbox problems fall through to the next one."""
        last: Exception | None = None
        for name in chain:
            try:
                self._provider(name).synthesize(req, raw)
                return name
            except (RateLimited, NeedsInbox) as e:
                last = e
                log.info("TTS %s: %s → next engine", name, type(e).__name__)
        raise last  # type: ignore[misc]

    def render_one(self, line: Line) -> Rendered:
        v = self._voice(line.role)
        chain = [p.strip() for p in v.provider.split(",") if p.strip()]
        extra = dict(v.extra)
        extra.update({k: line.meta[k] for k in ("take", "emotion") if line.meta.get(k)})   # per-line take/emotion
        req = TTSRequest(line.text, v.voice, v.style, v.speed, extra, line_id=line.id, inbox=self.inbox)
        # cache key: the first engine of the chain + content (a fallback take is stored under the same key)
        made = inbox_file(req) if chain[0] in ("aistudio", "inbox") else None     # a new hand-made take replaces the old one
        k = key(self._provider(chain[0]).cache_salt(), req.text, req.voice, req.style, req.speed, req.extra, *([sha(made)] if made else []))
        out = self.cache.path("tts", k, "wav")
        issues: list[str] = []
        if not self.cache.has("tts", k, "wav", line.text):
            tt = {"giong": req.voice, "kieu": req.style, "vai": line.role}
            with self.cache.make("tts", k, "wav", line.text, **tt) as tmp, tempfile.TemporaryDirectory() as d:
                raw = Path(d) / "raw.wav"
                for attempt in range(self.cfg.max_retries + 1):
                    used = self._synth_chain(req, raw, chain)
                    run(["-i", raw, "-af",
                         "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                         "silenceremove=start_periods=1:start_threshold=-45dB,areverse",
                         "-ar", "48000", "-ac", "2", tmp])
                    issues = check_speech(tmp, line.text)
                    if not issues or used in ("aistudio", "inbox"):   # human-made takes are not re-generated automatically
                        break
                    log.warning("QC %s attempt %d: %s", line.id, attempt + 1, issues)
                    tmp.unlink(missing_ok=True)
                if not tmp.exists():
                    run(["-i", raw, "-ar", "48000", "-ac", "2", tmp])   # keep last take, flagged
        return Rendered(line, out, duration(out), issues)

    def render_all(self, lines: list[Line]) -> list[Rendered]:
        def safe(l):
            try:
                return self.render_one(l)
            except NeedsInbox:
                return l.id
        with ThreadPoolExecutor(max_workers=max(1, self.cfg.concurrency)) as ex:
            res = list(ex.map(safe, lines))
        missing = [r for r in res if isinstance(r, str)]
        if missing:
            from .providers.inbox import inbox_dir
            v = self._voice(next(l.role for l in lines if l.id == missing[0]))
            raise InboxPending(missing, str(inbox_dir(TTSRequest("", extra=v.extra, inbox=self.inbox)) / "_requests.jsonl"))
        bad = [r.line.id for r in res if r.qc]
        log.info("TTS done: %d lines, %d flagged %s", len(res), len(bad), bad[:10])
        return res
