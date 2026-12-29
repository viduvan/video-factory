import json, shutil, subprocess, zipfile
from pathlib import Path
import numpy as np
import pytest
from vf.core.llm import FakeLLM
from vf.story import assist, ingest, studio
from vf.voice.engine import DummyEngine
from vf.voice.reading import score, to_spoken
from vf.voice.record import record_line
from vf.voice.store import Locked, Store

ROOT = Path(__file__).resolve().parent.parent
TEXT = "Mở màn.\n\nChương 1: Bến sông\n\nNăm 1945, An mới 7 tuổi.\n\n“Về ăn cơm thôi con!”\n\n[Bố] Đi nhanh lên!\n\nChương 2: Trở về\n\n[cười] Nhiều năm sau, An trở về làng cũ."


@pytest.fixture
def tale(tmp_path):
    d = tmp_path / "truyen"; shutil.copytree(ROOT / "examples/story_demo", d, ignore=shutil.ignore_patterns("out", ".vfcache"))
    (d / "input/truyen.txt").write_text(TEXT, encoding="utf-8")
    y = (d / "project.yaml").read_text(); (d / "project.yaml").write_text(y.replace("width: 1280, height: 720", "width: 320, height: 180"))
    return d


def record(d):
    s = Store(d); s.save_config({"voice": "co_san:A"})
    for x in s.lines():
        record_line(s, x, DummyEngine(), {}, ref=s.voice_for(x["role"]))
    return s


def test_cue_tags_are_not_roles(tale):
    L = Store(tale).lines()
    assert [x["role"] for x in L] == ["narrator"] * 4 + ["Bố", "narrator", "narrator"]
    assert L[-1]["t"].startswith("[cười]") and to_spoken(L[-1]["t"]).startswith("[cười]")
    assert score("[cười] Xin chào.", "xin chào") == 1


def test_docx(tmp_path):
    f = tmp_path / "a.docx"; w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    with zipfile.ZipFile(f, "w") as z:
        z.writestr("word/document.xml", f'<w:document xmlns:w="{w}"><w:body><w:p><w:r><w:t>Chương 1: A</w:t></w:r></w:p><w:p/><w:p><w:r><w:t>Xin </w:t></w:r><w:r><w:t>chào.</w:t></w:r></w:p></w:body></w:document>')
    assert ingest.read_text(f) == "Chương 1: A\n\nXin chào."
    f.write_bytes(b"x")
    with pytest.raises(ValueError):
        ingest.read_text(f)


def test_guess_roles_ignores_bad_answers_and_respects_user(tale):
    s = Store(tale); ids = [x["id"] for x in s.lines()]
    llm = FakeLLM(queue=[json.dumps({"1": "Mẹ", "2": "X", "bịa": "X", "0": ["rác"]})])
    assist.guess_roles(s, llm)
    assert [x["role"] for x in s.lines()][2:5] == ["narrator", "Mẹ", "Bố"]         # chỉ câu thoại; thẻ [Bố] thắng
    s.set_roles({ids[3]: "Bà"}, by_user=True)
    assist.guess_roles(s, FakeLLM(queue=['{"1": null}', "[]"]))
    s.set_roles({ids[3]: "Mẹ"}, by_user=False)
    assert s.lines()[3]["role"] == "Bà"
    v = s.view(); s.save_text(v["text"].replace("Mở màn.", "Mở màn.\n\nThêm đoạn."), v["etag"])
    assert Store(tale).lines()[4]["role"] == "Bà"                                   # chèn đoạn không mất vai


def test_changing_voice_asks_for_new_takes(tale):
    s = record(tale); i = s.lines()[3]["id"]
    s.set_heard(i, True); s.set_roles({i: "Mẹ"}, True); s.save_config({"roles": {"Mẹ": "co_san:B"}})
    assert [x["id"] for x in studio.todo(s)] == [i]
    with pytest.raises(ValueError, match="1 câu"):
        studio.export(s)
    record_line(s, s.lines()[3], DummyEngine(), {}, ref="co_san:B")
    assert not studio.todo(s)


def test_export_versions_chapters_and_lock(tale):
    s = record(tale); steps = []
    (tale / "nhac").mkdir(); subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=220:d=7", str(tale / "nhac/tao_story_1.wav")], check=True)
    studio.save_settings(s, {"nhac": {"files": ["nhac/tao_story_1.wav"]}})
    v = studio.export(s, say=lambda **k: steps.append(k["msg"]))
    assert v["n"] == 1 and (tale / v["file"]).exists() and steps[0] == "Ghép giọng"
    assert [c for _, c in v["moc"]] == ["Mở đầu", "Chương 1: Bến sông", "Chương 2: Trở về"] and v["moc"][0][0] == 0
    srt = (tale / v["srt"]).read_text()
    assert "1945" in srt and "[cười]" not in srt
    ok = {x["ten"]: x["ok"] for x in v["do"]}
    assert ok["Phụ đề"] and ok["Độ dài hình và tiếng"] and ok["Khoảng lặng dài nhất"] and ok["Khớp lời đọc"]
    w = studio.export(s, chs=[2], name="Tập 2", kind="am_thanh")
    assert w["n"] == 2 and w["file"].endswith("v2_tap_2.m4a") and w["moc"] == [[0.0, "Chương 2: Trở về"]]
    studio.export(s, chs=[1], kind="thu")
    assert [x["n"] for x in studio.versions(s)] == [2, 1] and not list(tale.glob("ban_xuat/.tam*"))
    assert "Giọng đọc và nhạc nền trong video được tạo bằng AI." in studio.publish_text(s, 1)["description"]
    p = tale / v["file"].replace(".mp4", ".json"); d = json.loads(p.read_text())
    p.write_text(json.dumps({**d, "do": [{**x, "ok": False} for x in d["do"]]}))
    with pytest.raises(ValueError, match="chưa đạt"):
        studio.lock_version(s, 1)
    p.write_text(json.dumps({**d, "do": [{**x, "ok": True} for x in d["do"]]})); studio.lock_version(s, 1)
    t = Store(tale)
    for f in (lambda: studio.export(t), lambda: studio.save_settings(t, {}), lambda: t.set_roles({}, True)):
        with pytest.raises(Locked):
            f()
    c = Store(tale.parent / studio.duplicate(t))
    assert not c.locked and not studio.todo(c) and not studio.versions(c)


def test_pictures_follow_chapter_names(tale):
    s = record(tale)
    assist.suggest_prompts(s, FakeLLM(queue=['{"items":[{"chapter":0,"prompt":"river"},{"chapter":"x"}]}']), [0, 1, 2])
    assist.draw(s, [0, 1, 2], "dummy", False)
    studio.save_settings(s, {"nen": {"kieu": "ve"}})
    v = studio.export(s); assert v["ai"]["anh"]
    x = s.view(); s.save_text(x["text"].replace("Chương 2: Trở về", "Chương 2: Hai mươi năm"), x["etag"])
    s = Store(tale); assert set(studio.pictures(s)["ch"]) == {"0", "1"}             # chương đổi tên: ảnh cũ không bị gắn nhầm
    with pytest.raises(ValueError, match="1 chương"):
        studio.background(s, {"kieu": "ve", "files": []}, {0: 0, 2: 1}, 2, s.proj.video, None, tale)


def test_music_bed_is_exact_and_smooth(tmp_path):
    import soundfile as sf
    a, b = tmp_path / "a.wav", tmp_path / "b.wav"
    for f, d in ((a, 5), (b, 9)):
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=f=300:d={d}", str(f)], check=True)
    studio.music_bed([a, b], 31.5, tmp_path / "o.wav"); x, sr = sf.read(tmp_path / "o.wav")
    assert len(x) == int(31.5 * sr)
    rms = [np.sqrt((x[i:i + sr // 2] ** 2).mean()) for i in range(2 * sr, 26 * sr, sr // 2)]
    assert min(rms) > 0.25 * max(rms)


def test_settings_reject_unknown_files(tale):
    s = Store(tale)
    for bad in ({"nen": {"files": ["../x.png"]}}, {"nen": {"kieu": "x"}}, {"nen": {"mau": "red"}}, {"nhac": {"gain": 9}}):
        with pytest.raises(ValueError):
            studio.save_settings(s, bad)
    studio.set_preset(s, "kinh-di"); assert Store(tale).proj.story.preset == "kinh-di"
    with pytest.raises(ValueError):
        studio.set_preset(s, "../x")


def test_vf_agents_uses_studio_takes(tale):
    s = record(tale)
    from vf.agents.runner import build
    from vf.core.llm import FakeLLM as Fk
    o = build(tale / "project.yaml", llm=Fk(handler=lambda *_: "{}"), auto_approve=True)
    from vf.agents.base import get_agent
    for t in ("ingest", "text_prep", "voice", "voice_qc"):
        rep = get_agent(o.tasks[t].agent).run(o.tasks[t], o.ctx)
    assert o.ctx.state["studio_takes"] and rep.metrics["bad"] == 0
    from vf.core.audio import assemble
    assert any("1945" in c.text for c in assemble(o.ctx.state["rendered"], tale / "x.wav"))


def test_publish_drops_invented_claims(tale):
    s = Store(tale)
    assist.write_publish(s, FakeLLM(queue=['{"title":"T","description":"D","tags":["Truyện có thật","truyện nghe",5],"hashtags":null}']))
    assert studio.publish_info(s)["tags"] == ["truyện nghe"]
    with pytest.raises(ValueError):
        assist.write_publish(s, FakeLLM(queue=["[]"]))


def test_story_without_music_has_no_long_silence_at_the_end(tmp_path):
    """Nghỉ cuối chương từng cộng dồn với đuôi phim thành 4 giây lặng, truyện không nhạc không chốt được."""
    import numpy as np, soundfile as sf
    from vf.story import studio
    (tmp_path / "giong/cau").mkdir(parents=True); t = np.arange(48000) / 48000
    for i in "ab":
        sf.write(str(tmp_path / f"giong/cau/{i}.wav"), .3 * np.sin(2 * np.pi * 220 * t), 48000)
    cues, total = studio.join_voice([({"id": i, "t": "Câu.", "role": "narrator"}, 4.0) for i in "ab"], tmp_path, tmp_path / "ra.wav")
    assert cues[1].start - cues[0].end < 4 and 1.5 < total - cues[1].end < 3


def test_reading_speed_changes_the_film_not_the_takes(tale):
    s = record(tale); base = s.speed(); was = s.view(); wavs = {p: p.read_bytes() for p in (tale / "giong/cau").glob("*.wav")}
    a = studio.export(s, kind="am_thanh")
    for v in (0.7, 1.5):
        s.save_config({"toc_do": v}); s = Store(tale); b = studio.export(s, kind="am_thanh")
        assert s.speed() == pytest.approx(base * v) and not studio.todo(s) and all(x["ok"] for x in b["do"] if x["ten"] in ("Khoảng lặng dài nhất", "Phụ đề", "Độ dài hình và tiếng", "Độ to"))
        assert (b["giay"] > a["giay"]) == (v < 1) and s.view()["lines"][0]["dai"] == pytest.approx(was["lines"][0]["dai"] / v)
    assert wavs == {p: p.read_bytes() for p in (tale / "giong/cau").glob("*.wav")}
