import json, subprocess
from pathlib import Path
import numpy as np
import pytest
from vf.footage import chu, dung, hinh, moc
from vf.footage.phim import Film
from vf.voice.engine import DummyEngine
from vf.voice.record import record_line
from vf.voice.store import Locked, Store

L = [("0000", 0, "Tháng 9 năm 1945. Hà Nội đông người."), ("0001", 0, "Rồi mùa đông tới."), ("0100", 1, "Người dân góp gạo, góp vải, góp vàng."), ("0101", 1, "Họ hỏi: “Bao giờ yên?”")]


def ff(*a):
    subprocess.run(["ffmpeg", "-y", "-v", "error", *map(str, a)], check=True)


@pytest.fixture
def film(tmp_path):
    d = tmp_path / "phim"; (d / "hinh").mkdir(parents=True); (d / "nhac").mkdir()
    for c in ("red", "green", "blue"):
        ff("-f", "lavfi", "-i", f"color={c}:s=320x180:r=25:d=20", "-f", "lavfi", "-i", "sine=f=330:d=20", d / f"hinh/{c}.mp4")
    ff("-f", "lavfi", "-i", "color=yellow:s=200x300", "-frames:v", 1, d / "hinh/anh.png")
    ff("-f", "lavfi", "-i", "sine=f=220:d=12", "-ac", 2, d / "nhac/a.wav")
    rows = [{"id": i, "ch": c, "t": t} for i, c, t in L]; rows.insert(2, {"id": "00G0", "ch": 0, "goc": "tiếng gốc"})
    (d / "loi.json").write_text(json.dumps(rows))
    (d / "project.yaml").write_text("name: thu\ntype: footage\nvideo: {width: 320, height: 180}\nbrand: {watermark_text: [A]}\n")
    n = lambda k, **kw: {"file": f"hinh/{k}", "ghi": "Nguồn " + k, **kw}
    (d / "phim.json").write_text(json.dumps({
        "nguon": {"do": n("red.mp4"), "xanh": n("green.mp4", cat="160:180:0:0"), "lam": n("blue.mp4"), "anh": n("anh.png")},
        "canh": {"0000": [{"nguon": "do", "giay": [1]}, {"tu": "Hà Nội", "nguon": "xanh", "giay": [2]}], "0100": [{"nguon": "anh"}, {"tu": "góp vàng", "nguon": "lam", "giay": [0]}]},
        "goc": {"00G0": {"nguon": "lam", "tu": 3, "dai": 2, "phu_de": [[0, 1.9, "Lời gốc"]]}}, "chuong": {"1": "Góp {của}"}, "nhac": {"0": {"file": "nhac/a.wav"}},
        "moc": [{"cau": "0000", "tu": "Tháng 9", "ngay": "09.1945", "dia": "HÀ NỘI"}], "chu": [{"cau": "0100", "tu": "góp gạo", "chu": "GẠO", "het": "góp vàng"}]}))
    s = Store(d); s.save_config({"voice": "co_san:A"})
    for x in s.lines():
        if not x.get("goc"):
            record_line(s, x, DummyEngine(), {}, ref="co_san:A")
    return d


def colours(f, n):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-vf", "crop=40:40:140:70,scale=1:1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    a = np.frombuffer(raw, "u1").reshape(-1, 3).astype(int); assert len(a) == n
    return ["vàng" if r > 150 and g > 150 else "đỏ" if r > 150 else "lam" if b > 150 else "xanh" for r, g, b in a]


def test_every_cut_lands_on_its_frame(film):
    s = Store(film); _, m, bad = dung.plan(s); assert not bad
    v = dung.export(s); n = m["S"][-1]["b"]; got = colours(film / v["file"], n)
    name = {"do": "đỏ", "xanh": "xanh", "lam": "lam", "anh": "vàng"}
    want = [name[c["nguon"]] for c in m["S"] for _ in range(c["b"] - c["a"])]
    assert [i for i in range(n - 24) if got[i] != want[i]] == []                       # bỏ giây cuối: phim tối dần
    ok = {x["ten"]: x["ok"] for x in v["do"]}
    assert all(ok[k] for k in ("Độ to", "Đỉnh âm thanh", "Khoảng lặng dài nhất", "Phụ đề", "Độ dài hình và tiếng", "Khung đen", "Dòng nguồn", "Hình và chữ gắn đúng chỗ")), v["do"]
    assert "Lời gốc" in (film / v["srt"]).read_text() and v["moc"][1][1] == "Góp {của}"
    first = {p: p.stat().st_mtime_ns for p in film.parent.glob("_kho/canh/*/*.mp4")}; assert first and not (film / ".vfcache").exists()
    assert dung.export(s, [1])["n"] == 2 and dung.export(s, [1], kind="thu")["file"].endswith("xem_thu.mp4")
    assert all(p.stat().st_mtime_ns == t for p, t in first.items()) and not list(film.glob("ban_xuat/.tam*"))
    (film / "studio.json").write_text('{"chot": {"n": 1}}')
    with pytest.raises(Locked):
        dung.export(Store(film))


def test_editing_words_reports_lost_anchors(film):
    rows = json.loads((film / "loi.json").read_text()); rows[0]["t"] = "Tháng 9 năm 1945. Thủ đô đông người."
    (film / "loi.json").write_text(json.dumps(rows)); s = Store(film)
    with pytest.raises(ValueError, match="1 câu"):
        dung.plan(s)
    record_line(s, s.lines()[0], DummyEngine(), {}, ref="co_san:A")
    _, m, bad = dung.plan(s)
    assert [x["id"] for x in bad] == ["0000"] and "Hà Nội" in bad[0]["msg"]
    assert m["S"][0]["nguon"] == "do" and m["S"][0]["b"] == m["S"][1]["a"]             # cảnh trước kéo dài, không hở hình


def test_missing_and_short_sources(film):
    d = json.loads((film / "phim.json").read_text()); d["canh"]["0000"][0]["giay"] = [19.5]; d["nguon"]["do"]["ghi"] = ""
    (film / "phim.json").write_text(json.dumps(d)); (film / "hinh/green.mp4").rename(film / "san.mp4")
    _, _, bad = dung.plan(Store(film)); t = " | ".join(x["msg"] for x in bad)
    assert "hết sớm" in t and "thiếu file hình green.mp4" in t and "Nguồn do: chưa ghi nguồn" in t
    with pytest.raises(ValueError, match="green.mp4"):
        dung.export(Store(film))
    d["canh"]["0000"][1]["san"] = "san.mp4"; (film / "phim.json").write_text(json.dumps(d))
    assert not any("thiếu" in x["msg"] for x in dung.plan(Store(film))[2])             # có cảnh cắt sẵn thì dùng


def test_anchor_finds_repeated_words():
    t = "góp gạo, góp vải, góp gạo"
    for p in (0, 9, 18):
        a = moc.anchor(t, p); assert moc.find(t, a["tu"], a.get("lan", 1)) == p
    assert moc.anchor(t, 9) == {"tu": "góp vải"} and moc.find(t, "không có") == -1


def test_close_cuts_and_safe_text():
    O = [{"id": "a", "ch": 0, "s": 0, "v": 0, "d": 2, "e": 2, "t": "một hai", "w": [(0, 0), (4, .01)]}]
    d = {"nhip": {"fps": 24, "nhanh": 1.0, "dan": 0}, "goc": {}, "canh": {"a": [{"nguon": "x"}, {"tu": "hai", "nguon": "y"}]}}
    S, bad = moc.scenes(O, 2, d); assert [(s["nguon"], s["a"], s["b"]) for s in S] == [("y", 0, 48)] and "quá sát" in bad[0]["msg"]
    assert chu.safe("{\\b1}x\ny") == "(/b1)x\\Ny"


def test_run_by_command(film):
    from vf import config
    from vf.footage.dung import run_footage
    p = config.load(film / "project.yaml"); assert p.type == "footage" and run_footage(p)["n"] == 1


def test_reading_speed_moves_words_and_pictures_together(film):
    s = Store(film); _, a, _ = dung.plan(s); s.save_config({"toc_do": 1.25}); _, b, bad = dung.plan(Store(film))
    x, y = ([o for o in m["O"] if o.get("t")][0] for m in (a, b))
    assert y["d"] == pytest.approx(x["d"] / 1.25, rel=1e-3) and b["T"] < a["T"]
    assert [t for _, t in y["w"]] == pytest.approx([t / 1.25 for _, t in x["w"]], abs=.01)
    assert [o["d"] for o in b["O"] if o.get("goc")] == [o["d"] for o in a["O"] if o.get("goc")]      # tiếng gốc giữ nguyên
