import json, shutil, subprocess
import pytest
from vf.footage import dohoa, dung, moc, sua, tai
from vf.footage.phim import Film
from vf.voice.files import Conflict, etag
from vf.voice.store import Store
from tests.test_footage import colours, ff, film  # noqa: F401


def put(d, **kw):
    return sua.save(Store(d), kw, etag(d / "phim.json"), d.parent)


def test_click_a_word_binds_a_scene(film):
    t = "Người dân góp gạo, góp vải, góp vàng."; C = sua.view(Store(film), film.parent)["phim"]["canh"]["0100"]
    put(film, canh={"0100": [*C, {"nguon": "do", "giay": ["2,5".replace(",", ".")], "p": t.index("góp vải"), "toc": 1.5}]})
    L = json.loads((film / "phim.json").read_text())["canh"]["0100"]
    assert [c["tu"] for c in L] == ["", "góp vải", "góp vàng"] and L[1] == {"tu": "góp vải", "nguon": "do", "giay": [2.5], "toc": 1.5}
    v = sua.view(Store(film), film.parent); assert v["vi_tri"]["canh"]["0100"] == [0, 19, 28] and not v["bad"]
    assert [s[1] for s in v["moc"]["S"] if s[0] == "0100"] == [0, 1, 2] and v["nguon"]["do"]["loai"] == "phim" and v["nguon"]["do"]["url"] == "phim/hinh/red.mp4"
    for bad in ({"nguon": "khong", "p": 0}, {"nguon": "do", "p": 3}, {"nguon": "do", "p": 19}, {"nguon": "do", "p": 10, "giay": ["x"]}):
        with pytest.raises(ValueError):
            put(film, canh={"0100": [*L, bad]})
    put(film, canh={"0100": []}); assert "0100" not in json.loads((film / "phim.json").read_text())["canh"]


def test_edits_are_checked(film, tmp_path):
    (tmp_path.parent / "ngoai.wav").write_bytes(b"x"); old = etag(film / "phim.json")
    for kw in ({"nhac": {"0": {"file": "../../ngoai.wav"}}}, {"nhac": {"0": {"file": "/etc/passwd"}}}, {"nguon": {"moi": {"ghi": "a"}}}, {"nguon": {"do": {"cat": "400:100:0:0"}}},
               {"moc": [{"cau": "0000", "p": 0, "ngay": ""}]}, {"goc": {"00G0": {"nguon": "lam", "tu": 0, "dai": 2, "phu_de": [[1, 2, "a"], [0, 1, "b"]]}}}, {"la": 1}):
        with pytest.raises(ValueError):
            put(film, **kw)
    assert etag(film / "phim.json") == old
    with pytest.raises(Conflict):
        sua.save(Store(film), {"ket": 3}, "cu", film.parent)
    put(film, moc=[{"cau": "0000", "p": 0, "ngay": "09.1945", "het": 3}], nguon={"do": {"cat": "160:90:0:0", "ghi": "X"}}, chuong={"0": {"ten": "Mở", "hien": False}}, am={"nhac": -25}, ket=2, logo=False)
    d = Film(Store(film)).d; assert d["moc"][0]["tu"] == "Tháng" and d["nguon"]["do"]["file"] == "hinh/red.mp4" and d["am"]["nhac"] == -25 and d["ket"] == 2 and not d["logo"]
    put(film, chuong={"1": {"ten": "Góp"}, "0": {"hien": True}}); c = Film(Store(film)).d["chuong"]; assert c[1] == {"ten": "Góp"} and c[0]["ten"] == "Mở" and c[0]["hien"]
    _, m, bad = dung.plan(Store(film)); assert m["O"][-1]["id"] == "KET" and not bad


def test_graphics_fill_their_scene(film):
    pytest.importorskip("playwright")
    c = dohoa.clean({"type": "cards", "data": {"heading": "<b>A</b> & B", "items": [{"label": "Gạo", "kw": "góp gạo"}, {"label": "Mất", "kw": "không có"}]}})
    assert c["data"]["heading"] == "&lt;b&gt;A&lt;/b&gt; &amp; B"
    k = sua.add_source(Store(film), "Ba thứ", canh=c, khong_ghi=True); (film / "do_hoa").mkdir()
    (film / "do_hoa/mau.js").write_text("const CANH={vang:(l,k)=>`<div style=\"position:absolute;inset:0;background:${l<k('Rồi mùa')+1?'#ff0':'transparent'}\"></div>`};")
    put(film, canh={"0100": [{"nguon": k, "p": 0}], "0001": [{"nguon": "do", "giay": [3], "p": 0, "do_hoa": "vang"}]})
    s = Store(film); v = sua.view(s, film.parent); assert v["lop"] == ["vang"] and ["không có" in x["msg"] for x in v["bad"]] == [True]
    r = dung.export(s, kind="thu"); _, m, _ = dung.plan(s); got = colours(film / r["file"], m["S"][-1]["b"])
    x = next(q for q in m["S"] if q["do_hoa"]); seen = got[x["a"]:x["b"]]; n = seen.count("vàng")
    assert abs(n - ((m['O'][[o['id'] for o in m['O']].index('0001')]['v'] - x['a'] / 24 + 1) * 24)) <= 1 and n < x["b"] - x["a"] and seen == ["vàng"] * n + ["đỏ"] * (len(seen) - n)      # lớp trong suốt nằm trên phim, đúng lúc
    assert sua.frame(s, k, 0).stat().st_size > 1000 and sua.frame(s, "xanh", 2).exists()
    (film / "do_hoa/mau.js").write_text("const CANH={khac:()=>''}")
    with pytest.raises(ValueError, match="vang"):
        dung.export(s, kind="thu")


def test_map_always_shows_both_archipelagos():
    c = dohoa.clean({"type": "map", "data": {"pins": [{"name": "Vĩnh Yên", "lat": "21,31", "lon": "105.6"}]}})
    assert [x["text"] for x in c["data"]["labels"]] == ["QĐ. Hoàng Sa", "QĐ. Trường Sa"]
    w, s, e, n = c["data"]["bounds"]; assert all(w < x["lon"] < e and s < x["lat"] < n for x in c["data"]["labels"])
    for d in ({"pins": [{"name": "A", "lat": "x", "lon": 1}]}, {"pins": [{"name": "A"}]}, {}):
        with pytest.raises(ValueError):
            dohoa.clean({"type": "map", "data": d})


def test_youtube(film, tmp_path, monkeypatch):
    for u in ("https://youtu.be/jNQXAC9IVRw?si=x", "https://www.youtube.com/watch?list=PL1&v=jNQXAC9IVRw&t=3s", "youtube.com/shorts/jNQXAC9IVRw"):
        assert tai.video_id(u) == "jNQXAC9IVRw"
    for u in ("https://evil.example/watch?v=jNQXAC9IVRw", "--exec=rm", "https://www.youtube.com/playlist?list=PL1", "file:///etc/passwd"):
        with pytest.raises(ValueError):
            tai.video_id(u)
    fake = tmp_path / "yt-dlp"; monkeypatch.setenv("VF_YTDLP", str(fake))
    def tool(body):
        fake.write_text("#!/bin/bash\nwhile [ \"$1\" != -o ]; do shift; done; out=${2/\\%(id)s.\\%(ext)s/jNQXAC9IVRw.mp4}\n" + body); fake.chmod(0o755)
    tool("echo 'ERROR: [youtube] jNQXAC9IVRw: Private video' >&2; exit 1")
    with pytest.raises(ValueError, match="Private video"):
        tai.download(Store(film), "https://youtu.be/jNQXAC9IVRw", film.parent)
    assert not list((film / "nguon").iterdir())
    tool(f"""echo 'TIN {{"title":"Phim cũ","channel":"Đài A","upload_date":"19990102"}}'; echo 'TIEN  50.0%'; cp '{film}/hinh/red.mp4' "$out" """)
    k = tai.download(Store(film), "https://youtu.be/jNQXAC9IVRw", film.parent); n = Film(Store(film)).d["nguon"][k]
    assert k == "phim_cu" and n["ghi"] == "Tư liệu: Đài A (YouTube)" and n["yt"]["ngay_dang"] == "02/01/1999" and (film / n["file"]).is_file()
    with pytest.raises(ValueError, match="đã có"):
        tai.download(Store(film), "https://youtu.be/jNQXAC9IVRw", film.parent)


def test_lock_only_whole_film_and_copy(film):
    from vf.story import studio
    s = Store(film); a = dung.export(s, [1]); b = dung.export(s); assert not a["ca_phim"] and b["ca_phim"]
    with pytest.raises(ValueError, match="cả phim"):
        studio.lock_version(s, a["n"])
    t = studio.publish_text(s, b["n"])["description"]; assert "NGUỒN HÌNH" in t and "Nguồn red.mp4" in t
    d = film.parent / studio.duplicate(s); c = Store(d); assert c.kind == "tulieu" and not c.locked and not (d / "ban_xuat").exists()
    assert (d / "hinh/red.mp4").stat().st_ino == (film / "hinh/red.mp4").stat().st_ino and (d / "phim.json").stat().st_ino != (film / "phim.json").stat().st_ino


def test_replace_a_source_file(film):
    from fastapi.testclient import TestClient
    from vf.ui.server import create_app
    read = lambda: json.loads((film / "phim.json").read_text()); d = read(); d["nguon"]["xanh"].update(diem_cat=[0, 5], yt={"kenh": "A"}); (film / "phim.json").write_text(json.dumps(d))
    old = (film / "hinh/green.mp4"); data = old.read_bytes(); old.unlink(); assert sua.view(Store(film), film.parent)["nguon"]["xanh"]["loai"] == "thieu"
    with TestClient(create_app(film.parent, 8787), base_url="http://127.0.0.1:8787", headers={"X-VF": "1"}) as c:
        up = lambda k, name, b: c.post(f"/api/p/{film.name}/phim/nguon/{k}/file", files={"file": (name, b)})
        r = up("xanh", "green.mp4", data); n = read()["nguon"]["xanh"]
        assert r.status_code == 201 and not r.json()["bo_cat"] and n["cat"] == "160:180:0:0" and n["diem_cat"] and n["yt"] and n["ghi"] == "Nguồn green.mp4"      # đúng file cũ: giữ mọi thứ
        assert read()["canh"] == d["canh"] and not dung.plan(Store(film))[2]
        ff("-f", "lavfi", "-i", "color=white:s=128x72:r=25:d=20", film / "nho.mp4"); r = up("xanh", "khac.mp4", (film / "nho.mp4").read_bytes()); n = read()["nguon"]["xanh"]
        assert r.json()["bo_cat"] and "cat" not in n and "diem_cat" not in n and "yt" not in n
        k = len(list((film / "nguon").iterdir())); assert up("khong", "a.mp4", data).status_code == 422 and up("xanh", "a.mp4", b"x").status_code == 422 and len(list((film / "nguon").iterdir())) == k
