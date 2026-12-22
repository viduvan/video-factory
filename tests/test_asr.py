"""load_whisper() must load torch first: ctranslate2 finds libcublas/libcudnn only once torch has loaded them."""
import subprocess, sys


def test_torch_is_loaded_before_whisper(tmp_path):
    (tmp_path / "torch.py").write_text("")
    (tmp_path / "faster_whisper.py").write_text(
        "import sys\nclass WhisperModel:\n    def __init__(self, *a, **k): self.torch_first = 'torch' in sys.modules\n")
    code = f"import sys; sys.path.insert(0, {str(tmp_path)!r})\nfrom vf.core.asr import load_whisper\nassert load_whisper().torch_first"
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
