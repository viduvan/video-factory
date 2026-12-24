"""Word times for the picture cues: Whisper anchors inside sentence times that are exact, because every sentence is its own TTS file."""
from __future__ import annotations
import difflib


def word_times(words: list[str], start: float, end: float, heard: list[tuple[str, float]]) -> list[float]:
    """Start time of each script word. `heard` = (normalised word, start); unmatched words are spread by length between anchors."""
    n = len(words)
    if not n:
        return []
    near = [(w, t) for w, t in heard if start - 0.15 <= t <= end]
    anchor = {0: start, n: end}
    for a, b, size in difflib.SequenceMatcher(None, words, [w for w, _ in near], autojunk=False).get_matching_blocks():
        for k in range(size):
            if a + k:
                anchor[a + k] = min(max(near[b + k][1], start), end)
    out = [0.0] * n
    keys = sorted(anchor)
    for i, j in zip(keys, keys[1:]):
        size = [max(1, len(w)) for w in words[i:j]]
        lo, hi, done = anchor[i], max(anchor[i], anchor[j]), 0
        for k, z in enumerate(size):
            out[i + k] = lo + (hi - lo) * done / sum(size)
            done += z
    for k in range(1, n):
        out[k] = max(out[k], out[k - 1])
    return [round(t, 3) for t in out]


def build(sentences: list[str], spans: list[tuple[float, float]], duration: float, norm, heard=()) -> dict:
    """timing.json of the engine."""
    rows = []
    for i, (text, (a, b)) in enumerate(zip(sentences, spans)):
        toks = [w for w in text.split() if norm(w)]
        ts = word_times([norm(w) for w in toks], a, b, list(heard))
        rows.append({"i": i, "text": text, "start": round(a, 3), "end": round(b, 3),
                     "words": [{"w": w, "n": norm(w), "t": t} for w, t in zip(toks, ts)]})
    return {"duration": round(duration, 3), "method": "whisper" if heard else "estimate", "matched": 1.0, "sentences": rows}


def estimate(sentences: list[str], pauses: list[float], wpm: float = 270.0) -> tuple[list[tuple[float, float]], float]:
    """Spans before any voice exists, so stills can be checked without TTS. wpm is without pauses, measured on VieNeu "Thiện Minh"."""
    t, spans = 0.4, []
    for s, p in zip(sentences, pauses):
        d = max(0.6, len(s.split()) * 60 / wpm)
        spans.append((t, t + d)); t += d + p
    return spans, t
