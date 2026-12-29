"""Kho tư liệu: ghi trọn vẹn hoặc không ghi, tìm được, nhận tư liệu cũ, giữ bản xuất."""
import json, os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import pytest
from vf import config, release
from vf.core import kho
from vf.core.kho import Kho
from vf.core.tts import Line, TTSService
from vf.config import TTSCfg, VoiceCfg
from tests.conftest import make_clip


def _put(a):
    root, i = a
    k = Kho(Path(root) / "_kho", f"p{i % 3}")
    for j in range(8):
        with k.make("img", f"k{j}", "png", f"ảnh {j}") as t:
            t.write_bytes(b"x" * 10)
    return k.has("img", "k3", "png")


def test_only_finished_things_count(tmp_path):
    k = Kho(tmp_path / "_kho", "phim_a")
    with pytest.raises(ValueError):
        with k.make("img", "ab1", "png", "Hồ Gươm") as t:
            t.write_bytes(b"do dang"); raise ValueError
    assert not k.has("img", "ab1", "png") and not list((tmp_path / "_kho/img").rglob("*.png"))
    with k.make("img", "ab1", "png", "Hồ Gươm, Hà Nội", may="dummy", seed=3) as t:
        t.write_bytes(b"anh")
    with k.make("lop", "cd2", "", "lớp") as d:
        (d / "1.png").write_bytes(b"12345")
    assert k.has("img", "ab1", "png") and k.path("img", "ab1", "png").read_bytes() == b"anh" and (k.path("lop", "cd2", "") / "1.png").exists()
    Kho(tmp_path / "_kho", "phim_b").has("img", "ab1", "png")
    n, L = k.find(["img"], "ha noi guom"); assert n == 1 and L[0]["du_an"] == ["phim_a", "phim_b"] and L[0]["tt"] == {"may": "dummy", "seed": 3}
    assert k.find(["img"], "100%")[0] == 0 and k.find(["img"], du_an="khac")[0] == 0 and k.sizes()["lop"]["byte"] == 5
    k.put_text("llm", "q", "trả lời", "hỏi"); assert k.text("llm", "q") == "trả lời" and k.text("llm", "z") is None
    assert k.clean() == 5 and not k.has("lop", "cd2", "") and k.has("img", "ab1", "png") and k.text("llm", "q")
    k.path("img", "ab1", "png").unlink(); assert not k.has("img", "ab1", "png")          # file mất thì tạo lại


def test_many_processes_open_and_write_at_once(tmp_path):
    with ProcessPoolExecutor(6) as ex:
        assert all(ex.map(_put, [(str(tmp_path), i) for i in range(12)]))
    n, L = Kho(tmp_path / "_kho").find(["img"]); assert n == 8 and L[0]["du_an"] == ["p0", "p1", "p2"]


def test_old_cache_is_adopted_once_without_touching_the_film(tmp_path):
    d = tmp_path / "cu"; c = d / ".vfcache"; (c / "tts").mkdir(parents=True); (c / "llm").mkdir(); (c / "tts_raw").mkdir()
    svc = TTSService(TTSCfg(narrator=VoiceCfg(provider="dummy")), Kho(tmp_path / "khac")); r = svc.render_one(Line("a", "Xin chào các bạn."))
    old = c / "tts" / r.wav.name; old.write_bytes(r.wav.read_bytes()); (c / "tts_raw/x.wav").write_bytes(b"1"); (c / "llm/h1.txt").write_text("đáp"); (c / "tts/tam_x.wav").write_bytes(b"1")
    (d / "ban_xuat").mkdir(); make_clip(d / "ban_xuat/v1_a.mp4", "red", 1); (d / "ban_xuat/v1_a.json").write_text(json.dumps({"n": 1, "ten": "A", "file": "ban_xuat/v1_a.mp4"}))
    (d / "out").mkdir(); (d / "out/a.mp4").write_bytes(b"1")                                        # đã có bản lưu: không liệt kê bản trong out/ nữa
    before = sorted((str(p), p.stat().st_mtime_ns) for p in d.rglob("*")); k = kho.of(d)
    assert k.root == tmp_path / "_kho" and before == sorted((str(p), p.stat().st_mtime_ns) for p in d.rglob("*"))
    assert k.text("llm", "h1") == "đáp" and k.sizes()["tts"]["n"] == 1 and [x["mo_ta"] for x in k.find(["phim"])[1]] == ["A"] and k.adopt(d) == 0
    got = TTSService(TTSCfg(narrator=VoiceCfg(provider="dummy")), k).render_one(Line("a", "Xin chào các bạn."))
    assert os.path.samefile(got.wav, old) and k.find(["tts"], "chao cac ban")[0] == 1                # dùng lại, có mô tả, không tốn thêm đĩa


def test_new_handmade_take_replaces_the_old_one(tmp_path):
    box = tmp_path / "tts_inbox"; box.mkdir(); svc = lambda: TTSService(TTSCfg(narrator=VoiceCfg(provider="aistudio,dummy")), Kho(tmp_path / "_kho"), inbox=box)
    a = svc().render_one(Line("m00", "Một câu để đọc thử.")).wav                                    # chưa có file: dùng giọng dự phòng
    raw = TTSService(TTSCfg(narrator=VoiceCfg(provider="dummy", speed=1.3)), Kho(tmp_path / "x")).render_one(Line("q", "Một câu khác hẳn, dài hơn nhiều.")).wav
    (box / "m00.wav").write_bytes(raw.read_bytes()); b = svc().render_one(Line("m00", "Một câu để đọc thử.")).wav
    assert a != b and svc().render_one(Line("m00", "Một câu để đọc thử.")).wav == b


def test_finished_films_are_kept(docu_proj):
    proj = config.load(docu_proj); out = proj.p("out"); out.mkdir(); f = out / "demo_docu_vi.mp4"
    make_clip(f, "red", 1); a = release.keep(proj, {"vi": str(f)}); assert release.keep(proj, {"vi": str(f)})[0]["n"] == a[0]["n"] == 1
    make_clip(f, "blue", 1); assert release.keep(proj, {"vi": str(f)})[0]["n"] == 2 and len(release.versions(proj.root)) == 2
    assert [x["tt"]["n"] for x in kho.of(proj.root).find(["phim"])[1]] == [2, 1]
