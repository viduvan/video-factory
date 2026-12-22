import json, shutil, yaml
from pathlib import Path
from vf import config
from vf.core.ffmpeg import duration, has_audio

ROOT = Path(__file__).resolve().parent.parent


def test_motion_render_all_styles_stills(tmp_path):
    from vf.motion.pipeline import run_motion
    from vf.motion import list_styles
    assert len(list_styles()) >= 5
    d = tmp_path / "m"; shutil.copytree(ROOT / "examples" / "motion_demo", d)
    for st in list_styles():
        cfg = yaml.safe_load((d / "project.yaml").read_text()); cfg["motion"]["style"] = st
        (d / "project.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True))
        r = run_motion(config.load(d / "project.yaml"), {"stills"})
        assert len(r["stills"]) == 9


def test_motion_full_render(tmp_path):
    from vf.motion.pipeline import run_motion
    d = tmp_path / "m"; shutil.copytree(ROOT / "examples" / "motion_demo", d)
    cfg = yaml.safe_load((d / "project.yaml").read_text())
    cfg["motion"]["fps"] = 4                                  # keep CI fast
    cfg["motion"]["watermark"] = True; cfg["brand"] = {"watermark_text": ["ChimSe", "@kentv2194"]}
    cfg["music"] = {"generator": "dummy", "mood": "hopeful", "track_len": 30}
    (d / "project.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True))
    r = run_motion(config.load(d / "project.yaml"))
    assert r["seconds"] > 30 and has_audio(r["video"])
    assert Path(r["srt"]).read_text().count("-->") == 9
    meta = json.loads((d / "out" / "youtube_metadata.json").read_text())
    assert meta["title"].startswith("Ngành Quản trị")
