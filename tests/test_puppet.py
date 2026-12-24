import json, shutil
from pathlib import Path
import pytest, yaml
from vf import config
from vf.puppet import timing as T

ROOT = Path(__file__).resolve().parent.parent
needs_engine = pytest.mark.skipif(not (ROOT / "third_party" / "2d-long-form" / "engine").exists(), reason="chưa có thư mục 2d-long-form")


@pytest.fixture
def proj_dir(tmp_path):
    pytest.importorskip("skia")
    d = tmp_path / "p"
    shutil.copytree(ROOT / "examples" / "puppet_demo", d, ignore=shutil.ignore_patterns("out", ".vfcache"))
    cfg = yaml.safe_load((d / "project.yaml").read_text())
    cfg["puppet"]["res"] = 720; cfg["tts"]["narrator"]["provider"] = "dummy"; cfg["music"] = {"generator": "pool"}
    (d / "project.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True))
    return d


def _story(d, fn):
    f = d / "story.json"; s = json.loads(f.read_text()); fn(s); f.write_text(json.dumps(s, ensure_ascii=False))


def test_word_times_use_heard_anchors_and_fill_gaps():
    t = T.word_times(["mot", "hai", "ba", "bon"], 1.0, 5.0, [("mot", 1.0), ("ba", 4.0)])
    assert t[0] == 1.0 and t[2] == 4.0 and 1.0 < t[1] < 4.0 < t[3] < 5.0


def test_word_times_without_speech_recognition_are_monotonic():
    t = T.word_times(["a", "bb", "ccc"], 0.0, 6.0, [])
    assert t == [0.0, 1.0, 3.0]


def test_word_times_ignore_same_word_in_another_sentence():
    assert T.word_times(["hoc", "chu"], 10.0, 12.0, [("hoc", 2.0), ("chu", 11.5)])[0] == 10.0


@needs_engine
def test_demo_checks_clean(proj_dir):
    from vf.puppet.pipeline import check
    assert check(config.load(proj_dir / "project.yaml"))["warnings"] == []


@needs_engine
def test_missing_sources_and_modern_clothes_are_flagged(proj_dir):
    from vf.puppet.pipeline import check
    (proj_dir / "sources.md").unlink(); _story(proj_dir, lambda s: s["cast"]["nam"].update(outfit="hoodie"))
    w = " ".join(check(config.load(proj_dir / "project.yaml"))["warnings"])
    assert "sources.md" in w and "hiện đại" in w


@needs_engine
@pytest.mark.parametrize("change, message", [
    (lambda s: s["cast"]["nam"].update(outfit="ao_dai_x"), "trang phục lạ"),
    (lambda s: s["shots"][0].update(places=[{"name": "HÀ NỘI"}]), "toạ độ thật")])
def test_bad_story_stops(proj_dir, change, message):
    from vf.puppet.pipeline import check
    _story(proj_dir, change)
    with pytest.raises(SystemExit, match=message):
        check(config.load(proj_dir / "project.yaml"))


@needs_engine
@pytest.mark.parametrize("bounds, on_map, inset", [([99, 7, 119, 24], 2, 0), ([104, 19, 108, 23], 0, 2), ([128, 30, 146, 45], 0, 0)])
def test_vietnam_maps_always_show_both_archipelagos(proj_dir, bounds, on_map, inset):
    from vf.puppet import pipeline as pl
    _story(proj_dir, lambda s: s["shots"][0].update(bounds=bounds))
    proj = config.load(proj_dir / "project.yaml"); render = pl.bridge.load(720); d, _ = pl._draft(proj); pl._built(render, d)
    from engine.shots import build
    m = build(render._G["tl"].shots[0], render._G["tl"], render._G["cast"], render._G["env"])
    assert (len(m.on_map), len(m.inset)) == (on_map, inset)


@needs_engine
def test_changed_costume_changes_segment_hash(proj_dir):
    from vf.puppet import pipeline as pl
    proj = config.load(proj_dir / "project.yaml"); render = pl.bridge.load(720); d, _ = pl._draft(proj); tl = pl._built(render, d)
    before = render.seg_hash(tl, 1, render.whip_flags(tl))
    _story(proj_dir, lambda s: s["cast"]["nam"].update(color="#112233")); d, _ = pl._draft(proj); tl = pl._built(render, d)
    assert render.seg_hash(tl, 1, render.whip_flags(tl)) != before


@needs_engine
def test_full_render(proj_dir):
    from vf.core.ffmpeg import has_audio
    from vf.puppet.pipeline import run_puppet
    from vf.review import _ebur
    (proj_dir / "script.txt").write_text("Hà Nội, tháng ba năm 1907. Một ngôi trường lạ vừa mở cửa.\n", encoding="utf-8")
    _story(proj_dir, lambda s: s.update(shots=[s["shots"][0], dict(s["shots"][1], chars=[{"id": "nam"}])]))
    r = run_puppet(config.load(proj_dir / "project.yaml"))
    assert has_audio(r["video"]) and r["shots"] == 2
    assert abs(_ebur(Path(r["video"]))["integrated_lufs"] + 16) <= 1.5
    assert "1907" in Path(r["srt"]).read_text(encoding="utf-8")


@needs_engine
def test_meal_scene_draws_phone_call_and_rejects_unknown_style(proj_dir):
    code = """
import sys, json
from vf import config
from vf.puppet import pipeline as P
P.check(config.%s(sys.argv[1]))
"""
    import subprocess, sys
    loader = "load" if hasattr(config, "load") else "load_project"
    meal = {"kind": "mamcom", "s": [0, 99], "time": "night", "empty": 960, "call": {"who": "lan", "at": 0.5},
            "chars": [{"id": "ba", "x": 500}, {"id": "lan", "x": 1300, "phone": {"down": 0.4}}]}

    def fn(s):
        n = max(x for sh in s["shots"] for x in sh.get("s", [])); meal["s"] = [0, n]; s["shots"] = [meal]
        s["cast"] = {"ba": {"outfit": "ao_nau", "hair": "bun", "gia": True}, "lan": {"outfit": "ao_phong"}}
    run = lambda: subprocess.run([sys.executable, "-c", code % loader, str(proj_dir / "project.yaml")], cwd=ROOT, capture_output=True, text=True)
    _story(proj_dir, fn); r = run(); assert r.returncode == 0, r.stderr
    meal["style"] = "khac"; _story(proj_dir, fn); r = run(); assert r.returncode != 0 and "nay hoặc xua" in r.stderr


@needs_engine
def test_speaker_prefix_picks_the_voice_and_is_not_read(proj_dir):
    from vf.puppet import bridge, pipeline as pl
    bridge.load(720)
    (proj_dir / "script.txt").write_text("Nhà có bốn người. Bà dọn năm bát.\nBÀ: Thừa đâu. Ngồi xuống đi!\nGhi chú: vẫn là người dẫn.\n", encoding="utf-8")
    proj = config.load(proj_dir / "project.yaml"); proj.tts.cast = {"bà": config.VoiceCfg(voice="Tova")}
    paras, roles = pl._script(proj)
    assert paras == [["Nhà có bốn người.", "Bà dọn năm bát."], ["Thừa đâu.", "Ngồi xuống đi!"], ["Ghi chú: vẫn là người dẫn."]]
    assert roles == ["narrator", "narrator", "bà", "bà", "narrator"]


@needs_engine
def test_unknown_speaker_stops(proj_dir):
    from vf.puppet import bridge, pipeline as pl
    bridge.load(720)
    (proj_dir / "script.txt").write_text("BA: Thừa đâu mà thừa.\n", encoding="utf-8")
    with pytest.raises(ValueError, match="BA"):
        pl._script(config.load(proj_dir / "project.yaml"))


@needs_engine
def test_concept_shots_build_and_reject_unknown_rope_end(proj_dir):
    from vf.puppet import pipeline as pl
    def fn(s):
        n = max(x for sh in s["shots"] for x in sh.get("s", [])); s["cast"] = {"a": {"outfit": "ao_phong"}, "b": {"outfit": "so_mi"}}
        s["shots"] = [{"kind": "soiday", "s": [0], "chars": [{"id": "a"}, {"id": "b", "at": 0.3}], "ropes": [{"from": "a", "to": "b", "label": "DÂY"}]},
                      {"kind": "tebao", "s": [1], "chars": [{"id": "a"}], "warp": 0.5}, {"kind": "cau", "s": [2], "who": "a"},
                      {"kind": "tebao", "s": [3], "mode": "body"},
                      {"kind": "the", "s": [4, n], "cards": [{"title": "SINH CON", "icon": "noi"}, {"icon": "gao"}, {}]}]
    _story(proj_dir, fn); proj = config.load(proj_dir / "project.yaml")
    assert len(pl.stills(proj, (0.9,))) >= 1
    _story(proj_dir, lambda s: s["shots"][0]["ropes"][0].update(to="c"))
    with pytest.raises(SystemExit, match="'c'"):
        pl.check(proj)


@needs_engine
def test_shrinking_house_people_count_and_family_on_bridge(proj_dir):
    from vf.puppet import pipeline as pl
    def fn(s):
        n = max(x for sh in s["shots"] for x in sh.get("s", [])); s["cast"] = {"a": {"outfit": "ao_phong"}, "b": {"outfit": "so_mi"}}
        s["shots"] = [{"kind": "colai", "s": [0], "shrink": 0.4, "chars": [{"id": "a", "to": 900}, {"id": "b", "go": True}]},
                      {"kind": "nguoi", "s": [1], "text": "1,5", "count": 1.5, "chars": [{"id": "a"}, {"id": "b"}]},
                      {"kind": "cau", "s": [2, n], "chars": [{"id": "a"}, {"id": "b", "s": 0.8}]}]
    _story(proj_dir, fn); proj = config.load(proj_dir / "project.yaml")
    assert len(pl.stills(proj, (0.9,))) >= 1
    _story(proj_dir, lambda s: s["shots"][1].update(count=3.5))
    with pytest.raises(SystemExit, match="4 nhân vật"):
        pl.check(proj)


@needs_engine
def test_meal_ghost_and_growing_table(proj_dir):
    from vf.puppet import pipeline as pl
    meal = {"kind": "mamcom", "empty": 960, "ghost": {"who": "a", "at": 0.1}, "chars": [{"id": "b", "x": 500}]}
    far = {"kind": "mamcom", "apart": {"at": 0.2, "to": [200, 1700]}, "chars": [{"id": "a", "x": 800}, {"id": "b", "x": 1100}]}
    def fn(s):
        n = max(x for sh in s["shots"] for x in sh.get("s", [])); s["cast"] = {"a": {"outfit": "ao_phong"}, "b": {"outfit": "so_mi"}}
        s["shots"] = [dict(meal, s=[0]), dict(far, s=[1]), {"kind": "soiday", "s": [2, n], "chars": [{"id": "a"}, {"id": "b"}], "ropes": [{"from": "a", "to": "b", "fray": 0.4}]}]
    _story(proj_dir, fn); proj = config.load(proj_dir / "project.yaml")
    assert len(pl.stills(proj, (0.9,))) >= 1
    _story(proj_dir, lambda s: s["shots"][1]["apart"].update(to=[200]))
    with pytest.raises(SystemExit, match="cần 2"):
        pl.check(proj)


@needs_engine
def test_washing_up_tree_and_law_icons(proj_dir):
    from vf.puppet import pipeline as pl
    def fn(s):
        n = max(x for sh in s["shots"] for x in sh.get("s", [])); s["cast"] = {"a": {"outfit": "ao_phong"}, "b": {"outfit": "so_mi"}}
        s["shots"] = [{"kind": "ruabat", "s": [0], "who": "b", "at": 0.1, "chars": [{"id": "a", "x": 1500}]}, {"kind": "ruabat", "s": [1], "who": "a", "style": "xua", "stack": 9},
                      {"kind": "cay", "s": [2], "roots": 0.1, "crown": 0.3, "chars": [{"id": "a", "x": 400}]},
                      {"kind": "the", "s": [3, n], "cards": [{"icon": "can", "n": 2, "sub": "PHỤ"}, {"icon": "nhan"}, {"icon": "luat"}]}]
    _story(proj_dir, fn); proj = config.load(proj_dir / "project.yaml")
    assert len(pl.stills(proj, (0.9,))) >= 1
    _story(proj_dir, lambda s: s["shots"][1].update(style="khac"))
    with pytest.raises(SystemExit, match="nay hoặc xua"):
        pl.check(proj)


@needs_engine
def test_ringing_call_and_mended_rope(proj_dir):
    from vf.puppet import pipeline as pl
    def fn(s):
        n = max(x for sh in s["shots"] for x in sh.get("s", [])); s["cast"] = {"a": {"outfit": "ao_phong"}, "b": {"outfit": "so_mi"}}
        s["shots"] = [{"kind": "mamcom", "s": [0], "empty": 960, "call": {"who": "b", "at": 0.1, "answer": 0.6}, "chars": [{"id": "a", "x": 1600, "phone": {"down": 0.1, "gone": True}}]},
                      {"kind": "soiday", "s": [1], "chars": [{"id": "a"}, {"id": "b", "move": {"at": 0.2, "to": 1200}}], "ropes": [{"from": "a", "to": "b", "mend": 0.4}]},
                      {"kind": "the", "s": [2, n], "cards": [{"icon": "bat"}]}]
    _story(proj_dir, fn); proj = config.load(proj_dir / "project.yaml")
    assert len(pl.stills(proj, (0.4, 0.9))) >= 1


def test_inbox_speed_shortens_the_take(tmp_path):
    from vf.core.ffmpeg import duration, run
    from vf.core.tts.base import TTSRequest, get_provider
    run(["-f", "lavfi", "-i", "sine=frequency=300:duration=2.2", tmp_path / "p000.wav"])
    get_provider("aistudio").synthesize(TTSRequest("x", speed=1.1, line_id="p000", inbox=str(tmp_path)), tmp_path / "out.wav")
    assert abs(duration(tmp_path / "out.wav") - 2.0) < 0.05
