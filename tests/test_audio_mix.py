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
