"""Speech recognition model shared by voice QC, review and the benchmark."""
from __future__ import annotations


def load_whisper():
    """faster-whisper large-v3-turbo on GPU. Raises ImportError when faster-whisper is not installed."""
    try:
        import torch  # noqa: F401  loads the pip CUDA libraries (libcublas, libcudnn) that ctranslate2 cannot find itself
    except ImportError:
        pass          # CUDA libraries may come from the system
    from faster_whisper import WhisperModel  # type: ignore
    return WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
