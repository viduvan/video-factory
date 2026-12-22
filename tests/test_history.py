import json, shutil, yaml
from pathlib import Path
import numpy as np
from vf import config
from vf.core.ffmpeg import has_audio

ROOT = Path(__file__).resolve().parent.parent
DEMO = ROOT / "examples" / "history_demo"


def test_geo_rings_pick_and_crop():
    from vf.motion.pipeline import geo_rings
    vn = geo_rings([102, 8, 115, 24])
    assert len(vn) > 20                                    # indochina 1:10m incl. small islands
    asia = geo_rings([99, 7, 147, 42]); world = geo_rings([-20, -40, 60, 40])
    assert asia and world


def test_sfx_kinds():
    from vf.motion.sfx import synth, KINDS, build_track
    for k in KINDS:
        y = synth(k); assert y.size > 1000 and np.isfinite(y).all() and np.abs(y).max() <= 1.0


def test_history_kw_present_and_types():
    from vf.motion.schema import MotionScript
    s = MotionScript.model_validate_json((DEMO / "motion.json").read_text(encoding="utf-8"))
    assert s.captions and s.sfx
    assert {"dateline", "map", "figure", "document", "chain", "archive"} <= {x.type for x in s.scenes}
    for sc in s.scenes:
        for key in ("items", "pins", "facts", "lines", "nodes", "routes"):
            for it in sc.data.get(key, []):
                if it.get("kw"):
                    assert it["kw"].lower() in sc.narration.lower(), (sc.type, it["kw"])


def test_history_stills_both_styles(tmp_path):
    from vf.motion.pipeline import run_motion
    for st in ("history-archive", "history-lacquer"):
        d = tmp_path / st; shutil.copytree(DEMO, d)
        cfg = yaml.safe_load((d / "project.yaml").read_text()); cfg["motion"]["style"] = st
        (d / "project.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True))
        s = json.loads((d / "motion.json").read_text()); s.pop("style"); (d / "motion.json").write_text(json.dumps(s, ensure_ascii=False))
        r = run_motion(config.load(d / "project.yaml"), {"stills"})
        assert len(r["stills"]) == 10
        html = (d / "out" / "motion.html").read_text()
        assert "VF Lora" in html and '"caps": true' in html and '"_sfx"' not in html


def test_history_full_render(tmp_path):
    from vf.motion.pipeline import run_motion
    d = tmp_path / "h"; shutil.copytree(DEMO, d)
    cfg = yaml.safe_load((d / "project.yaml").read_text())
    cfg["motion"]["fps"] = 4; cfg["music"] = {"generator": "dummy", "mood": "history", "track_len": 40}
    (d / "project.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True))
    r = run_motion(config.load(d / "project.yaml"))
    assert r["seconds"] > 60 and has_audio(r["video"]) and (d / "out" / "sfx.wav").exists()
