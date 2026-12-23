"""Speech recognition model shared by voice QC, review and the benchmark."""
from __future__ import annotations
import difflib, re


def load_whisper():
    """faster-whisper large-v3-turbo on GPU. Raises ImportError when faster-whisper is not installed."""
    try:
        import torch  # noqa: F401  loads the pip CUDA libraries (libcublas, libcudnn) that ctranslate2 cannot find itself
    except ImportError:
        pass          # CUDA libraries may come from the system
    from faster_whisper import WhisperModel  # type: ignore
    return WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")


def _words(text: str) -> list[str]:
    return re.sub(r"[^\w\s]", " ", text.lower()).split()


def similarity(ref: str, hyp: str) -> float:
    """0..1 match between script and transcript, ignoring case and punctuation.

    Aligns by word (fast on a whole film), then compares letters where words differ, so one misheard letter in a short
    line costs little. autojunk=False: by default difflib drops frequent items from 200 items up, which ruins the score.
    """
    a, b = _words(ref), _words(hyp)
    total = len("".join(a)) + len("".join(b))
    if not total:
        return 1.0
    same = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        x, y = "".join(a[i1:i2]), "".join(b[j1:j2])
        if op == "equal":
            same += len(x)
        elif op == "replace":
            same += sum(m.size for m in difflib.SequenceMatcher(None, x, y, autojunk=False).get_matching_blocks())
    return 2 * same / total
