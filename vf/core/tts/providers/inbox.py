"""'aistudio' / 'inbox' provider: audio made OUTSIDE the pipeline – e.g. by Claude driving the Google AI Studio
'Generate speech' page in a browser (as for the ĐKNT video), or by hand.

Flow: run → missing lines are written to <inbox>/_requests.jsonl (id, text, voice, style) → the voice task pauses
("waiting") → Claude/you create <inbox>/<line_id>.wav (any audio format ffmpeg reads) → `vf agents run` again."""
from __future__ import annotations
import json, os, re, shutil, threading
from pathlib import Path
from ..base import TTSProvider, TTSRequest, NeedsInbox, register

_lock = threading.Lock()
EXTS = (".wav", ".mp3", ".m4a", ".ogg", ".flac")


def inbox_dir(req: TTSRequest) -> Path:
    return Path(req.inbox or req.extra.get("inbox") or os.environ.get("VF_TTS_INBOX", "tts_inbox"))


def _file(d: Path, line_id: str) -> Path | None:
    return next((f for ext in EXTS if (f := d / f"{line_id}{ext}").exists() and f.stat().st_size > 2000), None)


def _rows(d: Path) -> dict[str, dict]:
    man = d / "_requests.jsonl"
    return {r["id"]: r for l in man.read_text(encoding="utf-8").splitlines() if l.strip() for r in [json.loads(l)]} if man.exists() else {}


def _write(p: Path, text: str) -> None:
    tmp = p.with_name(f".tam_{os.getpid()}_{p.name}"); tmp.write_text(text, encoding="utf-8"); tmp.replace(p)


def _old_text(d: Path, line_id: str, f: Path, text: str, note: bool = False) -> bool:
    """True when this very file was already used for another wording: the script changed, the voice did not."""
    p = d / "_da_nhan.json"; seen = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    st = f.stat(); mark = [f.name, st.st_size, st.st_mtime_ns]; r = seen.get(line_id)
    if r and r["file"] == mark:
        return r["text"] != text
    if note:
        seen[line_id] = {"text": text, "file": mark}; _write(p, json.dumps(seen, ensure_ascii=False, indent=1))
    return False


def inbox_file(req: TTSRequest) -> Path | None:
    d = inbox_dir(req); f = _file(d, req.line_id)
    if f is None:
        return None
    with _lock:
        return None if _old_text(d, req.line_id, f, req.text, note=True) else f


def receive(d: Path, line_id: str, src: Path) -> Path:
    """Put one audio file in the inbox as the take of `line_id`; the previous one is kept in _cu/."""
    d.mkdir(parents=True, exist_ok=True); fin = d / f"{line_id}{src.suffix.lower()}"
    while old := next((f for ext in EXTS if (f := d / f"{line_id}{ext}").exists()), None):
        (d / "_cu").mkdir(exist_ok=True); old.replace(d / "_cu" / f"{line_id}_{old.stat().st_mtime_ns}{old.suffix}")
    tmp = d / f".tam_{os.getpid()}_{fin.name}"; shutil.copyfile(src, tmp); tmp.replace(fin)
    return fin


def requests(d: Path) -> list[dict]:
    """Every line asked for so far: {id, text, voice, style, file}; file is None while the audio is missing or reads an older wording."""
    out = []
    order = lambda r: [(0, int(x), "") if x.isdigit() else (1, 0, x) for x in re.split(r"(\d+)", r["id"])]      # lines are asked for in parallel: S2 before S10
    for r in sorted(_rows(d).values(), key=order):
        f = _file(d, r["id"]); out.append({**r, "file": None if f is None or _old_text(d, r["id"], f, r["text"]) else f.name})
    return out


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
            rows, new = _rows(d), {"id": req.line_id, "text": req.text, "voice": req.voice, "style": req.style}
            if rows.get(req.line_id) != new:
                rows[req.line_id] = new
                _write(d / "_requests.jsonl", "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows.values()))
        raise NeedsInbox(req.line_id)


@register
class InboxAlias(InboxTTS):
    name = "inbox"
