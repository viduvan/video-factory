import json, re, shutil, yaml
from pathlib import Path
import pytest
from pydantic import ValidationError
from vf import config
from vf.core.ffmpeg import has_audio

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "examples" / "bach_dang_3d"
NARR = "Quân giặc tiến vào. Khi triều rút, cọc lộ ra. Thuyền giặc vướng cọc."


def _script(**data):
    from vf.motion.schema import MotionScript
    return MotionScript.model_validate({"title": "x", "scenes": [{"type": "scene3d", "narration": NARR, "data": data}]})


def test_unknown_world_or_shot_is_rejected_early():
    ok = [{"shot": "doan-thuyen"}]
    _script(world="song-bai-coc", shots=ok)
    for bad in ({"world": "khong-co", "shots": ok}, {"world": "song-bai-coc", "shots": [{"shot": "sai-ten"}]},
                {"world": "song-bai-coc", "shots": []}, {"shots": ok}):
        with pytest.raises(ValidationError):
            _script(**bad)


def test_catalog_matches_world_files():
    from vf.motion.world3d import WORLDS, WORLDS_DIR
    assert {p.stem for p in WORLDS_DIR.glob("*.js")} == set(WORLDS)
    for name, w in WORLDS.items():
        block = re.search(r"const SHOTS = \{(.*?)\n  \};", (WORLDS_DIR / f"{name}.js").read_text(encoding="utf-8"), re.S).group(1)
        assert set(re.findall(r"^    '([a-z-]+)'", block, re.M)) == set(w["shots"])


def test_shots_are_contiguous_and_follow_keywords():
    from vf.motion.pipeline import build_data
    s = _script(world="song-bai-coc", shots=[{"shot": "doan-thuyen"}, {"shot": "trieu-rut", "kw": "triều rút"}, {"shot": "va-coc", "kw": "Thuyền giặc"}])
    T = {"s": 0.0, "e": 14.0, "v": 1.4, "vd": 10.0}
    d = build_data(s, [T], [])
    sh = d["scenes"][0]["data"]["shots"]
    assert sh[0]["t0"] == 0.0 and sh[-1]["t1"] == 14.0
    assert all(a["t1"] == b["t0"] for a, b in zip(sh, sh[1:]))
    kw = 1.4 + 10 * NARR.find("triều rút") / len(NARR)
    assert 0 <= kw - sh[1]["t0"] <= 0.5                                      # cut lands just before the word
    crash = [t for t, k in d["_sfx"] if k == "crash"]
    assert crash == pytest.approx([sh[2]["t0"] + h for h in sh[2]["hits"]]) and crash[-1] < 14.0


def test_2d_videos_do_not_load_three(tmp_path):
    from vf.motion.pipeline import build_data, build_html
    from vf.motion.schema import MotionScript
    s = MotionScript.model_validate({"title": "x", "scenes": [{"type": "quote", "narration": "a b", "data": {"quote": "q"}}]})
    h = build_html(build_data(s, [{"s": 0, "e": 3, "v": 1, "vd": 1}], []), "edu-navy", tmp_path / "a.html").read_text()
    assert "three.module" not in h and "stage3d.js" not in h


def _demo(tmp_path, **motion):
    d = tmp_path / "m"; shutil.copytree(DEMO, d)
    cfg = yaml.safe_load((d / "project.yaml").read_text()); cfg["motion"].update(motion)
    cfg["music"] = {"generator": "dummy", "mood": "history", "track_len": 20}
    (d / "project.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True))
    return d


def test_scene3d_stills_show_a_picture_per_shot(tmp_path):
    from PIL import Image, ImageStat
    from vf.motion.pipeline import run_motion
    r = run_motion(config.load(_demo(tmp_path) / "project.yaml"), {"stills"})
    assert len(r["stills"]) == 5                                             # 3 shots + 2 flat scenes
    ims = [Image.open(p).convert("L").resize((96, 54)) for p in r["stills"][:3]]
    assert all(ImageStat.Stat(i).stddev[0] > 15 for i in ims)               # not blank
    assert len({i.tobytes() for i in ims}) == 3


def test_scene3d_render_is_repeatable(tmp_path):
    from vf.motion.pipeline import run_motion, render_frames
    d = _demo(tmp_path, fps=1)
    r = run_motion(config.load(d / "project.yaml"))
    assert has_audio(r["video"]) and Path(r["srt"]).read_text().count("-->") == 3
    a, b = (render_frames(d / "out" / "motion.html", d / n, times=[2.0, 9.0]) for n in "ab")
    from PIL import Image, ImageChops
    for x, y in zip(a, b):
        diff = ImageChops.difference(Image.open(x).convert("L"), Image.open(y).convert("L"))
        assert sum(v * n for v, n in enumerate(diff.histogram())) / (1920 * 1080) < 1
