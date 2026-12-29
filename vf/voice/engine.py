"""Máy đọc (VieNeu) và máy nghe (Whisper). Engine giả dùng cho test: VF_VOICE_ENGINE=dummy."""
from __future__ import annotations
import os
from pathlib import Path


BATCH = 24             # số câu đọc cùng lúc (đo 29/12/2026 trên A5000 16 GB: nhanh hơn từng câu khoảng 13 lần)
WINDOW_S, GAP_S = 27.0, 0.6      # Whisper luôn nghe trọn 30 giây: xếp nhiều câu vào một cửa sổ, cách nhau một quãng lặng


def windows(secs: list[float]) -> list[list[int]]:
    """Chia các câu theo thứ tự vào những cửa sổ không quá WINDOW_S giây."""
    out, end = [], 0.0
    for i, s in enumerate(secs):
        if not out or end + GAP_S + s > WINDOW_S:
            out.append([]); end = -GAP_S
        out[-1].append(i); end += GAP_S + s
    return out


def share(words: list[tuple[float, float, str]], spans: list[tuple[float, float]]) -> list[tuple[str, list]]:
    """Trả mỗi từ nghe được về câu chứa nó; mốc giây tính lại từ đầu câu."""
    out = [("", []) for _ in spans]
    for a, b, w in words:
        mid = (a + b) / 2
        k = min(range(len(spans)), key=lambda j: max(spans[j][0] - mid, mid - spans[j][1], 0))
        s, e = spans[k]; cut = lambda t: round(min(max(t, s), e) - s, 2)
        out[k][1].append([cut(a), cut(b), w]); out[k] = (out[k][0] + w, out[k][1])
    return [(t.strip(), ws) for t, ws in out]


def load_16k(wav: Path):
    """Như decode_audio của faster-whisper, nhưng hàm đó dọn bộ nhớ mỗi lần gọi (0,1 giây một câu)."""
    import soundfile as sf
    from scipy.signal import resample_poly
    a, sr = sf.read(str(wav), dtype="float32", always_2d=True)
    return resample_poly(a.mean(1), 16000, sr).astype("float32")


class OneByOne:
    """Cách làm theo lô cho máy chỉ biết làm từng câu."""
    def read_many(self, texts: list[str], voice: dict, wavs: list[Path]) -> None:
        for t, w in zip(texts, wavs):
            self.read(t, voice, w)

    def hear_many(self, wavs: list[Path], expected: list[str]) -> list[tuple[str, list]]:
        return [self.hear(w, t) for w, t in zip(wavs, expected)]


class RealEngine(OneByOne):
    sample_rate = 48000

    def __init__(self):
        os.environ.setdefault("HF_HUB_OFFLINE", "1")          # model đã có trên máy; không hỏi mạng mỗi lần nạp
        from ..core.asr import load_whisper
        self._w = load_whisper()
        from vieneu import Vieneu
        self._v = Vieneu()

    def read(self, text: str, voice: dict, wav: Path) -> None:
        import numpy as np, soundfile as sf
        a = np.asarray(self._v.infer(text=text, temperature=0.7, **voice), dtype="float32").ravel()
        if len(a) < self.sample_rate // 10:
            raise ValueError("máy đọc không tạo ra tiếng")
        sf.write(str(wav), a, self.sample_rate)

    def read_many(self, texts: list[str], voice: dict, wavs: list[Path]) -> None:
        """Câu nào máy đọc không ra tiếng thì không có file wav."""
        import numpy as np, soundfile as sf
        for a, w in zip(self._v.infer_batch(texts, temperature=0.7, batch_size=BATCH, **voice), wavs):
            a = np.asarray(a, dtype="float32").ravel()
            if len(a) >= self.sample_rate // 10:
                sf.write(str(w), a, self.sample_rate)

    def hear_many(self, wavs: list[Path], expected: list[str]) -> list[tuple[str, list]]:
        import numpy as np
        from faster_whisper import BatchedInferencePipeline
        sr = 16000; au = [load_16k(w) for w in wavs]
        out: list = [None] * len(wavs); buf, clips, spans, order, n = [], [], [], [], 0
        gap = np.zeros(int(GAP_S * sr), "float32")
        for g in windows([len(a) / sr for a in au]):
            if len(au[g[0]]) / sr > WINDOW_S:                     # câu dài hơn một cửa sổ: nghe riêng
                out[g[0]] = self.hear(wavs[g[0]], expected[g[0]]); continue
            start = n
            for i in g:
                spans.append((n / sr, (n + len(au[i])) / sr)); order.append(i); buf += [au[i], gap]; n += len(au[i]) + len(gap)
            clips.append({"start": start / sr, "end": n / sr})
        if clips:
            segs = BatchedInferencePipeline(self._w).transcribe(np.concatenate(buf), language="vi", clip_timestamps=clips, batch_size=8,
                                                                beam_size=5, word_timestamps=True)[0]
            for i, r in zip(order, share([(float(w.start), float(w.end), w.word) for s in segs for w in s.words or []], spans)):
                out[i] = r
        return out

    def hear(self, wav: Path, expected: str) -> tuple[str, list]:
        segs = list(self._w.transcribe(load_16k(wav), language="vi", condition_on_previous_text=False, beam_size=5, word_timestamps=True)[0])
        return "".join(s.text for s in segs).strip(), [[round(float(w.start), 2), round(float(w.end), 2), w.word] for s in segs for w in s.words or []]


class DummyEngine(OneByOne):
    """Tiếng bíp dài theo chữ. Câu có "[kém]" luôn bị nghe sai. VF_DUMMY_DELAY: giây chờ mỗi lượt."""
    sample_rate = 24000

    def read(self, text: str, voice: dict, wav: Path) -> None:
        import time
        from ..core.tts.base import TTSRequest, get_provider
        from ..core.tts import providers  # noqa: F401
        time.sleep(float(os.environ.get("VF_DUMMY_DELAY", "0")))
        get_provider("dummy").synthesize(TTSRequest(text, voice=str(voice)), wav)

    def hear(self, wav: Path, expected: str) -> tuple[str, list]:
        return ("zzz" if "[kém]" in expected else expected), []


def load():
    return DummyEngine() if os.environ.get("VF_VOICE_ENGINE") == "dummy" else RealEngine()
