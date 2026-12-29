"""Bảng điều khiển docu, motion, puppet: cấu hình, nội dung, giọng AI Studio, clip, duyệt, chạy thật qua hàng đợi."""
import json, subprocess
import pytest, yaml
pytest.importorskip("fastapi")
from vf.core.tts.providers.inbox import requests
from vf.core.yamlset import update
from tests.conftest import make_clip
from tests.test_ui import wait, web  # noqa: F401


def new(c, kind, **kw):
    s = c.post("/api/projects", json={"kind": kind, "title": "Phim: “thử” 1907", **kw}); assert s.status_code == 201, s.text
    return s.json()["slug"], f"/api/p/{s.json()['slug']}/vf"


def fast(c, u, **kw):
    """Giọng giả, không nhạc, để test không cần GPU."""
    e = c.get(u).json()["etag"]; r = c.put(u, json={"etag": e, "doi": {"tts.narrator.provider": "dummy", "music.enabled": False, **kw}}); assert r.status_code == 200, r.text


def tone(p, s=2):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=f=180:d={s}", "-af", "volume=0.3", str(p)], check=True); return p


def test_yaml_keeps_comments():
    t = "name: a  # tên\ntts:\n  # máy đọc\n  narrator: {provider: dummy, voice: Riko}   # ghi chú\nmusic: {}\nmood:\npublish:\n  tags:\n    - a\n    - b\n  title: 'cũ'\n"
    n = update(t, {"tts.narrator.voice": "Giọng: \"A\" # 1", "tts.narrator.speed": 1.1, "music.enabled": False, "publish.tags": ["x", "y"], "publish.title": "mới", "docu.topic": "Đề tài", "mood": "vui"})
    d = yaml.safe_load(n); assert d["tts"]["narrator"] == {"speed": 1.1, "provider": "dummy", "voice": 'Giọng: "A" # 1'} and d["publish"] == {"tags": ["x", "y"], "title": "mới"} and d["docu"] == {"topic": "Đề tài"} and d["mood"] == "vui"
    assert "# tên" in n and "  # máy đọc" in n and "# ghi chú" in n


def test_settings_and_files_are_checked(web):
    s, u = new(web, "motion", mau="history"); v = web.get(u).json(); d = web.root / s
    assert v["title"] == "Phim: “thử” 1907" and v["cau_hinh"]["motion.style"] == "history-archive" and len(v["canh"]) > 3 and "# đổi provider" in (d / "project.yaml").read_text()
    put = lambda **k: web.put(u, json={"etag": web.get(u).json()["etag"], "doi": k}).status_code
    assert put(**{"motion.style": "khong_co"}) == 422 and put(**{"tts.narrator.provider": "gemini,la"}) == 422 and put(**{"out_dir": "/tmp"}) == 422 and put(**{"docu.topic": "x"}) == 422 and put(**{"tts.narrator.speed": "1,1"}) == 200
    assert web.put(u, json={"etag": "cu", "doi": {"publish.title": "x"}}).status_code == 409 and yaml.safe_load((d / "project.yaml").read_text())["tts"]["narrator"]["speed"] == 1.1
    f = web.get(u + "/tep", params={"ten": "motion.json"}).json(); bad = lambda t: web.put(u + "/tep", json={"ten": "motion.json", "etag": f["etag"], "chu": t})
    assert "dòng 1" in bad("{x").json()["detail"] and "scenes.0" in bad('{"title":"a","scenes":[{"type":"la","narration":"b"}]}').json()["detail"] and web.get(u + "/tep", params={"ten": "../a"}).status_code == 404
    y = web.get(u + "/tep", params={"ten": "project.yaml"}).json(); assert web.put(u + "/tep", json={"ten": "project.yaml", "etag": y["etag"], "chu": "type: story"}).status_code == 422
    (d / "project.yaml").write_text("type: motion\nname: [a"); w = web.get(u).json(); assert "dòng" in w["loi"] and web.get(u + "/tep", params={"ten": "project.yaml"}).json()["chu"]
    assert next(x for x in web.get("/api/projects").json() if x["slug"] == s)["kind"] == "motion" and web.get("/api/p/khong/vf").status_code == 404


def test_motion_stills_with_handmade_voices(web):
    s, u = new(web, "motion"); d = web.root / s; fast(web, u, **{"tts.narrator.provider": "aistudio"}); m = json.loads((d / "motion.json").read_text()); m["scenes"] = m["scenes"][:2]; (d / "motion.json").write_text(json.dumps(m, ensure_ascii=False))
    j = wait(web, web.post(u + "/viec", json={"viec": "anh_mau"}).json()["id"], sec=60); assert "2 câu" in j["msg"]
    v = web.get(u).json(); assert [x["id"] for x in v["giong"]] == ["m00", "m01"] and not v["giong"][0]["file"]
    up = lambda n: web.post(u + "/giong", files={"file": (n, tone(web.root / "a.wav").read_bytes())}).status_code
    assert up("EPU_m00.wav") == 201 and up("m01.wav") == 201 and up("m07.wav") == 422 and all(x["file"] for x in web.get(u).json()["giong"])
    j = wait(web, web.post(u + "/viec", json={"viec": "anh_mau"}).json()["id"], sec=60); v = web.get(u).json(); assert [x["canh"] for x in v["anh"]] == [0, 1], j
    m["scenes"][0]["narration"] = "Lời mới hoàn toàn."; (d / "motion.json").write_text(json.dumps(m, ensure_ascii=False))
    j = wait(web, web.post(u + "/viec", json={"viec": "anh_mau"}).json()["id"], sec=60); assert "1 câu" in j["msg"]                    # sửa lời: không dùng lại giọng đọc lời cũ
    assert [x["text"] for x in requests(d / "tts_inbox") if not x["file"]] == ["Lời mới hoàn toàn."]
    assert up("m00.wav") == 201 and len(list((d / "tts_inbox/_cu").iterdir())) == 1


def test_requested_lines_are_listed_in_film_order(tmp_path):
    (tmp_path / "_requests.jsonl").write_text("".join(json.dumps({"id": i, "text": "a"}) + "\n" for i in ("m10", "m02", "S01_b", "m00")))
    assert [r["id"] for r in requests(tmp_path)] == ["S01_b", "m00", "m02", "m10"]


def test_docu_build_review_and_kept_versions(web):
    s, u = new(web, "docu"); d = web.root / s; fast(web, u)
    assert "S01, S02, S03" in web.post(u + "/viec", json={"viec": "dung"}).json()["detail"] and web.post(u + "/viec", json={"viec": "review"}).status_code == 422
    for i, c in (("S01", "red"), ("S02", "green"), ("S03", "blue")):
        make_clip(web.root / "c.mp4", c); assert web.post(f"{u}/clip/{i}", files={"file": ("x.mp4", (web.root / "c.mp4").read_bytes())}).status_code == 201
    assert web.post(f"{u}/clip/S09", files={"file": ("x.mp4", (web.root / "c.mp4").read_bytes())}).status_code == 422
    j = wait(web, web.post(u + "/viec", json={"viec": "dung"}).json()["id"], sec=90); v = web.get(u).json(); assert "bản v" in j["msg"] and len(v["versions"]) == 2 and v["dang"]["title"], j       # vi và en
    j = wait(web, web.post(u + "/viec", json={"viec": "review"}).json()["id"], sec=90); r = web.get(u).json()["review"]; assert r["video"] and r["video"][0]["to"] and not r["cu"]
    assert web.get(f"/media/{s}/{r['video'][0]['to'][0]}").status_code == 200
    k = web.get("/api/kho", params={"nhom": "phim", "du_an": s}).json(); assert k["tong_so"] == 2 and k["nhom"]["giong"]["n"] >= 2


def test_docu_approve_and_reject(web, monkeypatch):
    from vf.agents.runner import build
    from vf.core.llm import FakeLLM
    s, u = new(web, "docu"); d = web.root / s; assert "Tài liệu nguồn" in web.post(u + "/viec", json={"viec": "doi"}).json()["detail"]
    (d / "research/notes.md").write_text("Tháng 3/1907 mở trường.")
    facts = lambda sysm, user: json.dumps({"facts": [{"claim": f"Dữ kiện {i}{' sửa' if 'YÊU CẦU SỬA' in user else ''}", "source": "notes.md", "quote": "…"} for i in range(9)]}) if "nghiên cứu lịch sử" in sysm else json.dumps({"results": [{"id": "faithful", "passed": True, "reason": "ok"}]})
    build(d / "project.yaml", llm=FakeLLM(handler=facts)).run()
    p = web.get(u).json(); c = p["cho"]; assert c["buoc"] == "research" and len(c["du_kien"]) == 9 and p["buoc"][0]["tt"] == "waiting_human" and web.post(u + "/viec", json={"viec": "doi"}).status_code == 422
    web.app.state.queue.add = lambda *a, **k: {"id": "x", **k}                                      # chỉ kiểm lệnh, không gọi Qwen3
    say = lambda ok, note="", h=c["hash"]: web.post(u + "/duyet", json={"ok": ok, "ghi_chu": note, "hash": h})
    assert say(True, h="cu").status_code == 409 and say(False).status_code == 422
    assert say(False, "Dữ kiện 3: thiếu nguồn").json()["viec"] == "doi" and web.get(u).json()["cho"] is None
    build(d / "project.yaml", llm=FakeLLM(handler=facts)).run(); c = web.get(u).json()["cho"]; assert "sửa" in c["du_kien"][0]["claim"]
    f = d / "out/factsheet.json"; t = f.read_text(); f.write_text(t + " "); assert say(True, h=c["hash"]).status_code == 422; f.write_text(t)
    assert say(True, h=c["hash"]).status_code == 202 and json.loads((d / "out/approvals.json").read_text())["research"]["ok"]


def test_store_page_reuses_material(web):
    from vf.core import kho
    s = web.post("/api/projects", json={"kind": "tulieu", "title": "A", "text": "Câu một."}).json()["slug"]; web.get(f"/api/p/{s}/phim")
    k = kho.Kho(web.root / "_kho", "khac")
    with k.make("img", "aa1", "png", "Phố cổ Hà Nội") as t:
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x36", "-frames:v", "1", str(t)], check=True)
    r = web.get("/api/kho", params={"nhom": "anh", "tim": "pho co"}).json(); i = r["muc"][0]["id"]; assert r["muc"][0]["dung_lai"] and web.get("/media/" + r["muc"][0]["tep"]).status_code == 200
    assert web.post(f"/api/kho/{i}/dung", json={"slug": s}).status_code == 201 and web.post(f"/api/kho/{i}/dung", json={"slug": s}).status_code == 422
    assert [n["ten"] for n in web.get(f"/api/p/{s}/phim").json()["nguon"].values()] == ["Phố cổ Hà Nội"] and web.post("/api/kho/don").json() == {"byte": 0} and web.get("/media/_kho/kho.db").status_code == 404


def test_puppet_stills(web):
    from vf.puppet.bridge import engine_dir
    if not (engine_dir() / "engine/render.py").exists():
        pytest.skip("thiếu engine nhân vật")
    s, u = new(web, "puppet"); fast(web, u, **{"puppet.res": 720}); wait(web, web.post(u + "/viec", json={"viec": "anh_mau"}).json()["id"], sec=90)
    v = web.get(u).json(); assert v["anh"] and any("cảnh" in x for x in v["kiem"]["table"]) and web.get(f"/media/{s}/{v['anh'][0]['file']}").status_code == 200
