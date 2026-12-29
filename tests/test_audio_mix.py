"""mix(): voice + music must work whatever the channel count of the voice (FFmpeg 4.4 needs an explicit layout)."""
import pytest
from vf.core.audio import mix
from vf.core.ffmpeg import duration, run


@pytest.mark.parametrize("channels,rate", [(1, 48000), (2, 48000), (1, 24000)])
def test_mix_voice_with_ducked_music(tmp_path, channels, rate):
    voice, music = tmp_path / "v.wav", tmp_path / "m.wav"
    run(["-f", "lavfi", "-i", f"sine=d=3:r={rate}", "-ac", channels, voice])
    run(["-f", "lavfi", "-i", "sine=300:d=3:r=48000", "-ac", 2, music])
    out = mix(voice, tmp_path / "o.wav", music)
    assert duration(out) == pytest.approx(3, abs=0.1)


@pytest.mark.parametrize("music", [True, False])
def test_mix_long_reaches_channel_loudness(tmp_path, music):
    from vf.core.audio import mix_long
    from vf.review import _ebur
    voice, bed = tmp_path / "v.wav", tmp_path / "m.wav"
    run(["-f", "lavfi", "-i", "sine=d=12:r=48000", "-af", "volume=-12dB", "-ac", 1, voice])
    run(["-f", "lavfi", "-i", "sine=300:d=12:r=48000", "-ac", 2, bed])
    out = mix_long(voice, tmp_path / "o.m4a", bed if music else None); e = _ebur(out)
    assert duration(out) == pytest.approx(12, abs=0.1)
    assert e["integrated_lufs"] == pytest.approx(-16, abs=1) and e["true_peak_dbfs"] <= -1
    assert {p.name for p in tmp_path.iterdir()} == {"v.wav", "m.wav", "o.m4a"}


def test_mix_long_survives_silence(tmp_path):
    from vf.core.audio import mix_long
    run(["-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", 3, tmp_path / "v.wav"])
    assert duration(mix_long(tmp_path / "v.wav", tmp_path / "o.m4a")) == pytest.approx(3, abs=0.1)
