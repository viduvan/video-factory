"""'aistudio' / 'inbox' provider: audio made OUTSIDE the pipeline – e.g. by Claude driving the Google AI Studio
'Generate speech' page in a browser (as for the ĐKNT video), or by hand.

Flow: run → missing lines are written to <inbox>/_requests.jsonl (id, text, voice, style) → the voice task pauses
("waiting") → Claude/you create <inbox>/<line_id>.wav (any audio format ffmpeg reads) → `vf agents run` again."""
from __future__ import annotations
import json, os, shutil, threading
from pathlib import Path
from ..base import TTSProvider, TTSRequest, NeedsInbox, register

_lock = threading.Lock()
EXTS = (".wav", ".mp3", ".m4a", ".ogg", ".flac")


def inbox_dir(req: TTSRequest) -> Path:
    return Path(req.inbox or req.extra.get("inbox") or os.environ.get("VF_TTS_INBOX", "tts_inbox"))


def inbox_file(req: TTSRequest) -> Path | None:
    d = inbox_dir(req)
    return next((f for ext in EXTS if (f := d / f"{req.line_id}{ext}").exists() and f.stat().st_size > 2000), None)


@register
class InboxTTS(TTSProvider):
    name = "aistudio"

    def cache_salt(self) -> str:
        return "inbox"

    def synthesize(self, req: TTSRequest, out_wav: Path) -> None:
        d = inbox_dir(req); d.mkdir(parents=True, exist_ok=True)
        if f := inbox_file(req):
            if f.suffix == ".wav" and req.speed == 1.0:
                shutil.copy(f, out_wav)
            else:
                from ...ffmpeg import run
                run(["-i", f] + (["-af", f"atempo={req.speed}"] if req.speed != 1.0 else []) + [out_wav])
            return
        with _lock:
            man = d / "_requests.jsonl"
            have = set()
            if man.exists():
                have = {json.loads(l)["id"] for l in man.read_text(encoding="utf-8").splitlines() if l.strip()}
            if req.line_id not in have:
                with open(man, "a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"id": req.line_id, "text": req.text, "voice": req.voice, "style": req.style},
                                        ensure_ascii=False) + "\n")
        raise NeedsInbox(req.line_id)


@register
class InboxAlias(InboxTTS):
    name = "inbox"
