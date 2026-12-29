"""Nén bằng card đồ hoạ: hỏng thì về CPU, lỗi khác thì không giấu."""
import subprocess
import pytest
from vf.core.ffmpeg import FFmpegError, duration
from vf.core.video import enc

SRC = ["-f", "lavfi", "-i", "testsrc=s=320x180:r=24:d=1"]


def codec(f):
    return subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,pix_fmt", "-of", "csv=p=0", str(f)], capture_output=True, text=True).stdout.strip()


def calls(monkeypatch, on, fail=""):
    seen = []
    def fake(args):
        seen.append("h264_nvenc" if "h264_nvenc" in args else "libx264")
        if fail and seen[-1] == "h264_nvenc":
            raise FFmpegError(fail)
    monkeypatch.setattr(enc, "gpu", lambda: on); monkeypatch.setattr(enc, "ffmpeg", fake)
    return seen


def test_card_fault_is_redone_on_cpu(monkeypatch):
    seen = calls(monkeypatch, True, "[h264_nvenc @ 0x1] OpenEncodeSessionEx failed: out of memory (10)")
    enc.run(["-i", "a", enc.H264(20), "b"]); assert seen == ["h264_nvenc", "libx264"]


def test_other_errors_are_not_hidden(monkeypatch):
    seen = calls(monkeypatch, True, "a.mp4: No such file or directory")
    with pytest.raises(FFmpegError):
        enc.run(["-i", "a.mp4", enc.H264(20), "b"])
    assert seen == ["h264_nvenc"]


def test_no_card_uses_cpu(monkeypatch):
    seen = calls(monkeypatch, False); enc.run([enc.H264(20)]); assert seen == ["libx264"]


def test_user_can_force_cpu(monkeypatch):
    monkeypatch.setenv("VF_ENCODER", "cpu"); enc.gpu.cache_clear()
    try:
        assert not enc.gpu()
    finally:
        enc.gpu.cache_clear()


@pytest.mark.parametrize("on", [True, False])
def test_real_file(tmp_path, monkeypatch, on):
    if on and not enc.gpu():
        pytest.skip("máy không có NVENC")
    monkeypatch.setattr(enc, "gpu", lambda: on)
    enc.run([*SRC, enc.H264(20), tmp_path / "a.mp4"])
    assert codec(tmp_path / "a.mp4") == "h264,yuv420p" and duration(tmp_path / "a.mp4") == pytest.approx(1, abs=.05)
