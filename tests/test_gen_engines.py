"""New local engines: dispatch, limits and config, without GPU or models."""
import stat
import pytest
from vf.config import MusicCfg
from vf.core import gen
from vf.core.cache import Cache


@pytest.fixture
def fake_sa3(tmp_path, monkeypatch):
    exe, log = tmp_path / "stable-audio", tmp_path / "args.txt"
    exe.write_text(f'#!/bin/bash\nprintf "%s\\n" "$@" > {log}\nfor o; do :; done\n'
                   'ffmpeg -loglevel error -y -f lavfi -i sine=d=1 "$o"\n')
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("VF_STABLEAUDIO_BIN", str(exe))
    return log


def test_stableaudio_cli_and_seed(fake_sa3, tmp_path):
    out = gen.gen_music("calm piano", 30, tmp_path / "m.wav", "stableaudio", seed=7)
    args = fake_sa3.read_text().splitlines()
    assert out.exists() and args[args.index("--seed") + 1] == "7" and args[args.index("--duration") + 1] == "30"


def test_stableaudio_track_len_is_capped(fake_sa3, tmp_path):
    tracks = gen.music_tracks("calm", 200, Cache(tmp_path / "c"), "stableaudio", track_len=150)
    args = fake_sa3.read_text().splitlines()
    assert len(tracks) == 2 and float(args[args.index("--duration") + 1]) == 120


def test_stableaudio_too_long_or_missing(fake_sa3, tmp_path, monkeypatch):
    with pytest.raises(ValueError):
        gen.gen_music("x", 121, tmp_path / "m.wav", "stableaudio")
    monkeypatch.setenv("VF_STABLEAUDIO_BIN", str(tmp_path / "nope"))
    with pytest.raises(RuntimeError, match="not found"):
        gen.gen_music("x", 10, tmp_path / "m.wav", "stableaudio")


def test_unknown_engines_rejected(tmp_path):
    with pytest.raises(ValueError):
        gen.gen_music("x", 10, tmp_path / "m.wav", "nope")
    with pytest.raises(ValueError):
        gen.gen_image("x", tmp_path / "i.png", engine="nope")


def test_config_accepts_new_engine():
    assert MusicCfg(generator="stableaudio").generator == "stableaudio"
