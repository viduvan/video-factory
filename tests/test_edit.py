"""Sửa dự án: chương thêm, sửa, đổi chỗ, xoá mà không mất giọng của chương khác; xoá dự án là hết dữ liệu trong kho."""
import json, sqlite3
import pytest
pytest.importorskip("fastapi")
from test_studio import record, tale  # noqa: F401
from test_ui import web, wait, film  # noqa: F401
from vf import removal
from vf.core import kho
from vf.core.llm import FakeLLM
from vf.story import assist, chapters, ingest, studio
from vf.voice.files import Conflict, etag
from vf.voice.store import Locked, Store

RX = r"^(Chương|CHƯƠNG|Chapter|Phần|PHẦN)\s+[\w\dIVXLC]+.*$"


def do(d, viec, **k):
    s = Store(d); return chapters.edit(s, viec, etag(s.text_path), **k)


def names(d):
    s = Store(d); return list(s.chapters(s.lines()).values())


@pytest.mark.parametrize("text", ["", "Chỉ một đoạn.", "Mở.\r\n\r\nChương 1\r\n\r\nChương 1: A\r\nliền dòng\r\n\r\nB", "Chương 1: A\n \t\nx\n\nChương 2\n\ny\n\nChương 3", "Chương 1\n\nChương 2", "\u00a0Chương  4: Z\n\n\u00a0\n\nz"])
def test_split_sees_the_same_chapters_as_the_reader(text):
    assert [p.title for p in chapters.split(text, RX)] == [c.title for c in ingest.split_chapters(ingest.normalize(text), RX)]


def test_moving_adding_and_deleting_keep_other_takes(tale):
    s = record(tale); old = {x["t"]: x["id"] for x in s.lines()}
    with pytest.raises(ValueError, match="Mở đầu"):
        do(tale, "doi", ch=0, toi=1)
    assert do(tale, "doi", ch=2, toi=1)["ch"] == 1 and names(tale) == ["Mở đầu", "Chương 2: Trở về", "Chương 1: Bến sông"]
    assert {x["t"]: x["id"] for x in Store(tale).lines()} == old and not studio.todo(Store(tale))       # dời chỗ không phải thu lại
    assert do(tale, "them", text="Đoạn mới.", ten="Kết")["ch"] == 3 and names(tale)[3] == "Chương 3: Kết"
    assert do(tale, "them", text="Chương 9: Dán\n\nMột.\n\nChương 10: Hai\n\nHai.", toi=0)["ch"] == 1
    assert names(tale)[:3] == ["Mở đầu", "Chương 9: Dán", "Chương 10: Hai"] and len(studio.todo(Store(tale))) == 6
    i = names(tale).index("Chương 2: Trở về"); gone = [x["id"] for x in Store(tale).lines() if x["ch"] == i]; k = kho.of(tale)
    n = k.sizes()["giong"]["n"]; do(tale, "xoa", ch=i)
    assert "Chương 2: Trở về" not in names(tale) and k.sizes()["giong"]["n"] == n - len(gone)
    assert not any((tale / "giong/luot" / g).exists() or (tale / f"giong/cau/{g}.wav").exists() for g in gone)
    assert not set(gone) & set(json.loads((tale / "giong/trang_thai.json").read_text())) and len(studio.todo(Store(tale))) == 6


def test_editing_one_chapter(tale):
    s = record(tale); r = chapters.read(s, 1)
    assert r["ten"] == "Chương 1: Bến sông" and r["text"].startswith("Năm 1945") and "[Bố]" in r["text"]
    do(tale, "sua", ch=1, ten="Bến cũ", text=r["text"].replace("7 tuổi", "8 tuổi"))
    assert names(tale)[1] == "Chương 1: Bến cũ" and len(studio.todo(Store(tale))) == 2                  # tên chương và một câu
    do(tale, "sua", ch=0, text="Mở màn."); assert names(tale)[0] == "Mở đầu"
    do(tale, "sua", ch=0, ten="Dạo đầu", text="Mở màn."); assert names(tale)[0] == "Chương 3: Dạo đầu"
    with pytest.raises(ValueError, match="chưa có chữ"):
        do(tale, "sua", ch=1, ten="X", text="  ")
    with pytest.raises(Conflict):
        chapters.edit(Store(tale), "xoa", "cu", ch=1)


def test_pictures_follow_their_chapter(tale):
    s = Store(tale); assist.suggest_prompts(s, FakeLLM(queue=["{}"]), [0, 1, 2]); assist.draw(s, [0, 1, 2], "dummy", False)
    was = {v["title"]: v["file"] for v in studio.pictures(s)["ch"].values()}
    do(tale, "doi", ch=1, toi=2); do(tale, "sua", ch=1, ten="Chương 2: Về", text="Xin chào.")
    now = studio.pictures(Store(tale))["ch"]
    assert now["2"]["file"] == was["Chương 1: Bến sông"] and now["1"] == {**now["1"], "title": "Chương 2: Về", "file": was["Chương 2: Trở về"]}
    do(tale, "xoa", ch=1); assert not (tale / was["Chương 2: Trở về"]).exists() and (tale / was["Chương 1: Bến sông"]).exists()


def test_names_say_which_chapters(tale):
    s = Store(tale)
    assert [studio.name_for(s, c).split(" – ", 1)[1:] for c in (None, [0, 1, 2], [2], [1, 2])] == [[], [], ["Chương 2: Trở về"], ["Chương 1, Chương 2"]]


def rows(root, q):
    db = sqlite3.connect(root / "_kho/kho.db"); r = db.execute(q).fetchall(); db.close(); return r


def test_deleting_a_project_leaves_nothing_of_it(web, tmp_path):
    a, b = film(web), film(web); d = web.root / a
    for s, sent in ((a, ["riêng", "chung"]), (b, ["chung"])):
        k = kho.of(web.root / s)
        for x in sent:
            if not k.has("img", f"{x}0000", "png"):
                with k.make("img", f"{x}0000", "png", x) as t:
                    t.write_bytes(b"x")
        k.put_text("llm", f"{s}00", "chữ")
    web.put(f"/api/p/{a}/config", json={"voice": "co_san:A"}); wait(web, web.post(f"/api/p/{a}/record", json={"mode": "thieu"}).json()["id"])
    info = web.get(f"/api/p/{a}/xoa").json(); n = info["luot"]; assert n >= 3 and info["kho"] == n + 2 and not info["go_ten"]
    assert web.post(f"/api/p/{a}/xoa", json={}).json() == {"kho": n + 2}
    assert not d.exists() and not list(web.root.glob(".xoa_*")) and [x["slug"] for x in web.get("/api/projects").json()] == [b]
    assert rows(web.root, f"SELECT 1 FROM dung WHERE du_an='{a}'") == [] and rows(web.root, f"SELECT 1 FROM tu_lieu WHERE tep LIKE '{a}/%'") == []
    assert sorted(x[0] for x in rows(web.root, "SELECT khoa FROM tu_lieu")) == sorted(["chung0000", f"{b}00"])
    assert [p.stem for p in (web.root / "_kho/img").rglob("*.png")] == ["chung0000"] and not any(j["project"] == a for j in web.get("/api/status").json()["jobs"])


def test_what_must_not_be_deleted(web):
    a, b = film(web), film(web); (web.root / "la").mkdir(); (web.root / "la/x.txt").write_text("của tôi")
    (web.root / b / "phim.json").write_text(json.dumps({"nguon": {"n": {"file": f"../{a}/nguon/x.mp4"}}}))
    r = web.post(f"/api/p/{a}/xoa", json={}); assert r.status_code == 409 and b in r.json()["detail"] and (web.root / a).exists()
    for bad in ("la", "_kho", "_studio", "..", "%2e%2e", "khong_co"):
        assert web.post(f"/api/p/{bad}/xoa", json={}).status_code in (403, 404, 405)
    assert (web.root / "la/x.txt").exists() and (web.root / "_kho/kho.db").exists()
    (web.root / b / "x_ban_chot.mp4").write_bytes(b"x")                                                   # đã chốt: phải gõ đúng tên
    assert web.put(f"/api/p/{b}/ten", json={"ten": "Khác"}).status_code == 423
    assert web.post(f"/api/p/{b}/xoa", json={"ten": "sai"}).status_code == 422 and (web.root / b).exists()
    assert web.post(f"/api/p/{b}/xoa", json={"ten": " phim  THỬ "}).status_code == 200 and not (web.root / b).exists()


def test_failed_delete_puts_the_project_back(tale, monkeypatch):
    monkeypatch.setattr(kho.Kho, "drop", lambda *a: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        removal.remove(tale)
    assert (tale / "project.yaml").exists()


def test_rename_and_chapters_by_api(web):
    s = web.post("/api/projects", json={"kind": "truyen", "title": "A", "text": "Mở.\n\nChương 1: X\n\nMột.\n\nChương 2: Y\n\nHai."}).json()["slug"]; u = f"/api/p/{s}"
    assert web.put(u + "/ten", json={"ten": " Tên  mới "}).status_code == 200 and web.get(u).json()["title"] == "Tên mới"
    assert web.put(u + "/ten", json={"ten": " "}).status_code == 422
    m = web.post("/api/projects", json={"kind": "motion", "title": "M"}).json()["slug"]
    web.put(f"/api/p/{m}/ten", json={"ten": "Tên: “lạ” #1"}); assert next(x for x in web.get("/api/projects").json() if x["slug"] == m)["title"] == "Tên: “lạ” #1"
    assert web.post(f"/api/p/{m}/xoa", json={}).status_code == 200
    assert web.get(u + "/chuong/1").json() == {"ten": "Chương 1: X", "text": "Một."}
    tag = web.get(u).json()["etag"]; r = web.post(u + "/chuong", json={"viec": "doi", "etag": tag, "ch": 2, "toi": 1}).json()
    assert r["ch"] == 1 and web.get(u).json()["chapters"]["1"] == "Chương 2: Y"
    assert web.post(u + "/chuong", json={"viec": "xoa", "etag": tag, "ch": 1}).status_code == 409


def test_quick_and_export_take_only_the_chosen_chapters(web):
    s = web.post("/api/projects", json={"kind": "truyen", "title": "A", "text": "Chương 1: X\n\nMột.\n\nChương 2: Y\n\nHai."}).json()["slug"]; u = f"/api/p/{s}"
    web.put(u + "/config", json={"voice": "co_san:A"}); assert web.post(u + "/viec", json={"kind": "nhanh", "chs": []}).status_code == 422
    wait(web, web.post(u + "/viec", json={"kind": "nhanh", "loai": "am_thanh", "chs": [1]}).json()[0]["id"], sec=60)
    v = web.get(u + "/dung").json(); assert v["versions"][0]["chuong"] == [1] and v["versions"][0]["ten"] == "A – Chương 2: Y" and list(v["todo"]) == ["0"]
    assert web.request("DELETE", u + "/ban_xuat/1").status_code == 200 and not list((web.root / s / "ban_xuat").glob("v*"))
    assert rows(web.root, "SELECT 1 FROM tu_lieu WHERE loai='phim'") == [] and web.request("DELETE", u + "/ban_xuat/1").status_code == 422


def test_speed_by_api(web):
    s = film(web); u = f"/api/p/{s}"
    assert web.put(u + "/config", json={"toc_do": 1.2}).json()["toc_do"] == 1.2 and web.get(u).json()["toc"] == 1.2
    assert web.put(u + "/config", json={"pron": {}}).json()["toc_do"] == 1.2
    assert [web.put(u + "/config", json={"toc_do": x}).status_code for x in (0.5, 3)] == [422, 422]
