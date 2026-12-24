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
