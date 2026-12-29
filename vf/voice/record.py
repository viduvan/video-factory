"""Thu một câu nhiều lượt, chấm bằng Whisper, giữ mọi lượt và chọn lượt tốt nhất."""
from __future__ import annotations
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator
import soundfile as sf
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
            best = _keep_take(store, line, wav, engine.hear(wav, line["t"]), pron, ref, best)
            if k + 1 >= policy.least and best[1] >= policy.good:
                break
    return _finish(store, line, best)


def record_batch(store: Store, lines: list[dict], engine, voice: dict, policy: Policy | None = None, ref: str = "") -> Iterator[dict]:
    """Như record_line nhưng đọc và nghe cả lô cùng một giọng; câu chưa đạt được gom lại đọc tiếp. Trả từng câu ngay khi xong."""
    policy = policy or POLICY[store.kind]
    pron = store.config()["pron"]; best: dict[str, tuple | None] = {}
    left = []
    for x in lines:
        if word_count(x["t"], pron):
            left.append(x); best[x["id"]] = None
        else:
            yield {"id": x["id"], "error": "câu không có chữ nào để đọc"}
    for k in range(policy.most):
        if not left:
            break
        with tempfile.TemporaryDirectory() as d:
            wavs = [Path(d) / f"{i}.wav" for i in range(len(left))]
            engine.read_many([to_spoken(x["t"], pron) for x in left], voice, wavs)
            got = [(x, w) for x, w in zip(left, wavs) if w.exists()]
            heard = engine.hear_many([w for _, w in got], [x["t"] for x, _ in got]) if got else []
            for (x, w), h in zip(got, heard):
                if score(x["t"], h[0], pron) < policy.good:             # nghe chung một cửa sổ có thể sót chữ: nghe riêng rồi mới chấm
                    h = engine.hear(w, x["t"])
                best[x["id"]] = _keep_take(store, x, w, h, pron, ref, best[x["id"]])
        again = []
        for x in left:
            b = best[x["id"]]
            if b and k + 1 >= policy.least and b[1] >= policy.good:
                yield _finish(store, x, b)
            else:
                again.append(x)
        left = again
    for x in left:
        yield _finish(store, x, best[x["id"]]) if best[x["id"]] else {"id": x["id"], "error": "máy đọc không tạo ra tiếng"}


def _keep_take(store: Store, line: dict, wav: Path, heard: tuple[str, list], pron: dict, ref: str, best: tuple | None) -> tuple:
    """Lưu một lượt; trả về (hạng, điểm, số lượt) tốt nhất tới lúc này."""
    sec = sf.info(str(wav)).duration; q = score(line["t"], heard[0], pron); toc = word_count(line["t"], pron) / max(0.1, sec)
    rank = q - max(0.0, abs(toc - TOC) - 0.5) * 0.05
    n = store.add_take(line, wav, {"diem": q, "nghe": heard[0], "tu": heard[1], "dai": sec, "toc": toc, "giong": ref})
    return (rank, q, n) if best is None or rank > best[0] else best


def _finish(store: Store, line: dict, best: tuple) -> dict:
    """Chọn lượt tốt nhất, trừ khi lượt đang dùng đáng giữ hơn."""
    cur = store.current(line["id"])
    worse = bool(cur and cur["t"] == line["t"] and not store.other_voice(line, cur) and best[1] < PASS <= cur.get("diem", 0))
    kept = store.keep_current(line) or worse
    if not kept:
        store.select(line["id"], best[2], by_user=False)
    return {"id": line["id"], "diem": best[1], "luot": best[2], "giu_luot_cu": kept}
