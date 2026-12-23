"""load_whisper() must load torch first: ctranslate2 finds libcublas/libcudnn only once torch has loaded them."""
import subprocess, sys


def test_torch_is_loaded_before_whisper(tmp_path):
    (tmp_path / "torch.py").write_text("")
    (tmp_path / "faster_whisper.py").write_text(
        "import sys\nclass WhisperModel:\n    def __init__(self, *a, **k): self.torch_first = 'torch' in sys.modules\n")
    code = f"import sys; sys.path.insert(0, {str(tmp_path)!r})\nfrom vf.core.asr import load_whisper\nassert load_whisper().torch_first"
    p = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr


REF = ("Ngày xưa, ở một ngôi làng nhỏ bên bờ sông Hồng, có một cậu bé tên là An. Mỗi sáng, An dậy thật sớm để giúp mẹ gánh nước. "
       "Con sông chảy hiền hòa, ánh nắng trải vàng trên mặt nước, và cậu thường ngồi trên bến, nhìn những con thuyền xuôi ngược.")


def test_similarity_long_text_with_one_wrong_word():
    from vf.core.asr import similarity
    hyp = REF.replace("gánh", "đánh").replace("xưa,", "xưa").replace("nước, và", "nước.  Và")
    assert 0.97 < similarity(REF, hyp) < 1


def test_similarity_ignores_case_and_punctuation():
    from vf.core.asr import similarity
    assert similarity("Xin chào, đây là An!", "xin chào đây là an") == 1


def test_similarity_short_line_with_one_misheard_letter_passes_qc():
    from vf.core.asr import similarity
    assert 0.8 < similarity("Mẹ gánh nước.", "Mẹ đánh nước.") < 1


def test_similarity_rejects_wrong_speech():
    from vf.core.asr import similarity
    assert similarity(REF, "Hãy đăng ký kênh để ủng hộ chúng tôi nhé") < 0.5
    assert similarity(REF, REF[:len(REF) // 2]) < 0.8
    assert similarity(REF, "") == 0


def test_similarity_is_fast_on_a_long_film():
    import time
    from vf.core.asr import similarity
    ref = " ".join(f"{REF} chương {i}" for i in range(60))      # ~15 000 characters
    t = time.time()
    assert similarity(ref, ref.replace("gánh", "đánh")) > 0.97
    assert time.time() - t < 10
