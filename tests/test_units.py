from types import SimpleNamespace
from vf.story import ingest
from vf.core import subs as S
from vf.core.audio import Cue
from vf.core.publish import chapters
from vf.core.cache import key

AUD = SimpleNamespace(pause_sentence=0.3, pause_paragraph=0.8, pause_chapter=2.0)


def test_chunk_respects_limit():
    para = " ".join(["Câu số %d dài vừa phải để thử tách đoạn." % i for i in range(40)])
    parts = ingest.chunk(para, 200)
    assert all(len(p) <= 200 for p in parts) and "".join(parts).replace(" ", "") == para.replace(" ", "")


def test_chapters_and_roles():
    txt = "Chương 1: A\n\nĐoạn một.\n\n[Mẹ] Về ăn cơm!\n\nChương 2: B\n\nĐoạn hai."
    chs = ingest.split_chapters(txt, r"^(Chương)\s+\d+.*$")
    assert [c.title for c in chs] == ["Chương 1: A", "Chương 2: B"]
    lines, marks = ingest.to_lines(chs, 500, AUD)
    assert any(l.role == "Mẹ" for l in lines)
    assert len(marks) == 2


def test_clamp_txt_moves_to_next_scene():
    spans = [(0, 10), (10.8, 20)]
    cues = [Cue(8, 14, "Tháng 3/1907", "Txt")]
    out = S.clamp_to_scenes(cues, spans)
    assert out[0].start >= 10.8 and out[0].end <= 20


def test_no_overlap_bottom():
    cues = S.no_overlap([Cue(0, 5, "a"), Cue(4, 6, "b", "Dial")])
    assert cues[0].end <= 4


def test_chapters_rules():
    assert chapters([(0, "a"), (5, "b"), (30, "c"), (90, "d")]) == [(0.0, "a"), (30, "c"), (90, "d")]


def test_cache_key_stable():
    assert key("x", 1, {"a": 1}) == key("x", 1, {"a": 1}) != key("x", 2)
