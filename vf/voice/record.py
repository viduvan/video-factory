"""Thu một câu nhiều lượt, chấm bằng Whisper, giữ mọi lượt và chọn lượt tốt nhất."""
from __future__ import annotations
import tempfile
from dataclasses import dataclass
from pathlib import Path
from ..core.ffmpeg import duration
from .reading import score, to_spoken, word_count
from .store import PASS, Store

TOC = 3.6      # số từ mỗi giây của giọng dẫn; lệch quá 0,5 thì trừ điểm


@dataclass(frozen=True)
class Policy:
    least: int     # số lượt tối thiểu
    most: int
    good: float    # khớp lời từ mức này thì thôi thu thêm


POLICY = {"tulieu": Policy(2, 3, 0.985), "truyen": Policy(1, 3, PASS)}


def voice_ref(store: Store, line: dict) -> str:
    ref = store.voice_for(line["role"])
    if not ref:
        raise ValueError("Chưa chọn giọng đọc")
    return ref


def record_line(store: Store, line: dict, engine, voice: dict, policy: Policy | None = None, ref: str = "") -> dict:
    policy = policy or POLICY[store.kind]
    pron = store.config()["pron"]
    if not word_count(line["t"], pron):
        raise ValueError("câu không có chữ nào để đọc")
    spoken, best = to_spoken(line["t"], pron), None
    with tempfile.TemporaryDirectory() as d:
        for k in range(policy.most):
            wav = Path(d) / "luot.wav"
            engine.read(spoken, voice, wav)
            heard, words = engine.hear(wav, line["t"])
            sec = duration(wav); q = score(line["t"], heard, pron); toc = word_count(line["t"], pron) / max(0.1, sec)
            rank = q - max(0.0, abs(toc - TOC) - 0.5) * 0.05
            n = store.add_take(line, wav, {"diem": q, "nghe": heard, "tu": words, "dai": sec, "toc": toc, "giong": ref})
            if best is None or rank > best[0]:
                best = (rank, q, n)
            if k + 1 >= policy.least and best[1] >= policy.good:
                break
    cur = store.current(line["id"])
    worse = bool(cur and cur["t"] == line["t"] and not store.other_voice(line, cur) and best[1] < PASS <= cur.get("diem", 0))
    kept = store.keep_current(line) or worse
    if not kept:
        store.select(line["id"], best[2], by_user=False)
    return {"id": line["id"], "diem": best[1], "luot": best[2], "giu_luot_cu": kept}
