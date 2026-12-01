import json
from vf import config
from vf.core.ffmpeg import duration


def test_story_e2e(story_proj):
    from vf.story.pipeline import run
    proj = config.load(story_proj)
    res = run(proj)
    assert duration(res["video"]) > 20
    out = story_proj.parent / "out"
    assert (out / "demo_truyen.vi.srt").read_text().count("-->") >= 8
    meta = json.loads((out / "youtube_metadata.json").read_text())
    assert len(meta["chapters"]) == 3
    # second run must be fully cached for TTS
    res2 = run(proj)
    assert res2["minutes"] == res["minutes"]


def test_docu_e2e(docu_proj):
    from vf.docu.pipeline import run_docu
    res = run_docu(config.load(docu_proj))
    for k in ("nosub", "vi", "en"):
        assert duration(res[k]) > 9
    ass = (docu_proj.parent / "out" / "demo_docu.en.ass").read_text()
    assert "March 1907" in ass and "\\fad(600,500)" in ass
