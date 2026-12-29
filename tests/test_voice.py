import json, shutil, subprocess
from pathlib import Path
import pytest
from vf.voice.engine import DummyEngine
from vf.voice.files import Conflict
from vf.voice.library import Library
from vf.voice.reading import score, to_spoken
from vf.voice.record import record_line
from vf.voice.store import Locked, Store

ROOT = Path(__file__).resolve().parent.parent


def tone(path, sec):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=f=200:d={sec}", str(path)], check=True)


@pytest.fixture
def film(tmp_path):
    d = tmp_path / "phim"; (d / "giong/cau").mkdir(parents=True)
    L = [{"id": "0000", "ch": 0, "t": "Tháng 3 năm 1988.", "bh": 1}, {"id": "0001", "ch": 0, "t": "Câu [kém] này."}]
    (d / "loi.json").write_text(json.dumps(L, ensure_ascii=False), encoding="utf-8")
    tone(d / "giong/cau/0000.wav", 1)
    (d / "giong/cau/0000.json").write_text(json.dumps({"id": "0000", "t": L[0]["t"], "diem": 1.0, "nghe": "x", "tu": [], "dai": 1.0, "toc": 3}))
    return d


@pytest.fixture
def tale(tmp_path):
    d = tmp_path / "truyen"
    shutil.copytree(ROOT / "examples/story_demo", d, ignore=shutil.ignore_patterns("out", ".vfcache"))
    return d


@pytest.mark.parametrize("a,b", [
    ("1.250.000 đồng", "một triệu hai trăm năm mươi nghìn đồng"), ("22,32 tạ", "hai mươi hai phẩy ba mươi hai tạ"),
    ("12/3/1968", "ngày mười hai tháng ba năm một nghìn chín trăm sáu mươi tám"), ("86%", "tám mươi sáu phần trăm"),
    ("năm 2005", "năm hai nghìn không trăm linh năm"), ("115", "một trăm mười lăm"), ("0912", "không chín một hai"), ("“21”", "hai mươi mốt")])
def test_numbers(a, b):
    assert to_spoken(a) == b


def test_pron_longest_first_and_score():
    assert to_spoken("Đại hội VI, VI", {"VI": "vi", "Đại hội VI": "Đại hội sáu"}) == "Đại hội sáu, vi"
    assert score("Năm 1945.", "năm 1945") == 1
    assert score("37.000 tấn", "37,000 tấn") == 1
    assert score("xin chào", "") == 0


def test_legacy_take_is_archived_before_replacement(film):
    s = Store(film); old = (film / "giong/cau/0000.wav").read_bytes()
    r = record_line(s, s.lines()[0], DummyEngine(), {})
    assert not r["giu_luot_cu"]
    assert (film / "giong/luot/0000/001.wav").read_bytes() == old
    assert [t["n"] for t in s.takes("0000")] == ["001", "002", "003"]            # cũ + ít nhất 2 lượt mới
    s.select("0000", "001", by_user=True)
    assert (film / "giong/cau/0000.wav").read_bytes() == old


def test_user_choice_is_kept_until_text_changes(film):
    s = Store(film); s.set_heard("0000", True)
    assert record_line(s, s.lines()[0], DummyEngine(), {})["giu_luot_cu"]
    v = s.view(); L = v["lines"]; L[0]["t"] = "Lời mới."
    s.save_lines(L, v["etag"])
    row = s.view()["lines"][0]
    assert row["tt"] == "cu" and not row["da_nghe"]
    assert not record_line(s, s.lines()[0], DummyEngine(), {})["giu_luot_cu"]
    assert s.view()["lines"][0]["tt"] == "dat"


def test_bad_take_uses_all_tries_and_does_not_replace_good_one(film, tale):
    s = Store(film)
    record_line(s, s.lines()[1], DummyEngine(), {})
    assert len(s.takes("0001")) == 3 and s.view()["lines"][1]["tt"] == "thap"
    t = Store(tale); x = t.lines()[1]
    record_line(t, x, DummyEngine(), {})
    assert len(t.takes(x["id"])) == 1                                             # truyện: đạt là dừng ở 1 lượt


def test_empty_text_is_an_error_for_that_line(film):
    s = Store(film)
    with pytest.raises(ValueError):
        record_line(s, {"id": "0009", "t": "…", "role": "narrator"}, DummyEngine(), {})


def test_save_lines(film):
    s = Store(film); v = s.view()
    rows = [v["lines"][0], {"ch": 0, "t": "Câu mới"}, {"ch": 2, "t": "", "goc": "phim gốc"}]
    s.save_lines(rows, v["etag"])
    d = json.loads((film / "loi.json").read_text())
    assert d[0] == {"id": "0000", "ch": 0, "t": "Tháng 3 năm 1988.", "bh": 1}      # khoá lạ được giữ
    assert d[1]["id"] == "0002" and d[2] == {"id": "0200", "ch": 2, "goc": "phim gốc"}
    with pytest.raises(Conflict):
        s.save_lines(rows, v["etag"])
    with pytest.raises(ValueError):
        s.save_lines([{"ch": 0, "t": " "}], s.view()["etag"])
    assert list((film / ".vfui/ban_cu").glob("loi.json.*"))


def test_locked_film_is_read_only(film):
    (film / "phim_ban_chot.mp4").write_bytes(b"")
    s = Store(film); before = sorted(p for p in film.rglob("*"))
    assert s.view()["locked"]
    for f in (lambda: s.save_lines([], "x"), lambda: s.set_heard("0000", True), lambda: s.save_config({}),
              lambda: record_line(s, s.lines()[0], DummyEngine(), {})):
        with pytest.raises(Locked):
            f()
    assert sorted(p for p in film.rglob("*")) == before


def test_story_keeps_ids_when_a_paragraph_is_inserted(tale):
    s = Store(tale); a = s.lines(); v = s.view()
    assert "Mẹ" in v["roles"]
    p = v["text"].replace("Con sông chảy", "Đoạn chèn thêm.\n\nCon sông chảy")
    s.save_text(p, v["etag"])
    b = Store(tale).lines(); by = {x["t"]: x["id"] for x in b}
    assert len(b) == len(a) + 1 and all(by[x["t"]] == x["id"] for x in a)
    s.save_text(p.replace("cậu bé tên là An", "cậu bé tên là Bình"), s.view()["etag"])
    c = Store(tale).lines()
    assert [x["id"] for x in c] == [x["id"] for x in b]                           # sửa đoạn: giữ mã, lượt cũ thành "cu"


def test_library(tmp_path):
    lib = Library(tmp_path); src = tmp_path / "a.wav"; tone(src, 6)
    for bad in [(0, 2, "a", "b", True), (0, 5, "a", "b", False), (0, 5, "a", " ", True), (3, 9, "a", "b", True)]:
        with pytest.raises(ValueError):
            lib.add(src, *bad)
    v = lib.add(src, 1, 5, "Giọng Đức", "Người thử", True)
    assert v["ref"].startswith("clone:giong_duc_") and Path(lib.resolve(v["ref"])["ref_audio"]).exists()
    assert lib.resolve("co_san:Thiện Minh") == {"voice": "Thiện Minh"}
    for ref in ("clone:../x", "clone:khong_co", "", "co_san:"):
        with pytest.raises(ValueError):
            lib.resolve(ref)
