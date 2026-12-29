import json, os, subprocess, time
import pytest
pytest.importorskip("fastapi")
from fastapi.testclient import TestClient
from vf.ui.jobs import Queue
from vf.ui.server import create_app

H = {"X-VF": "1"}


@pytest.fixture
def web(tmp_path, monkeypatch):
    monkeypatch.setenv("VF_VOICE_ENGINE", "dummy")
    with TestClient(create_app(tmp_path / "projects", 8787), base_url="http://127.0.0.1:8787", headers=H) as c:
        c.root = tmp_path / "projects"
        yield c


def wait(c, jid, want=("xong",), sec=30):
    end = time.time() + sec
    while time.time() < end:
        j = next(x for x in c.get("/api/status").json()["jobs"] if x["id"] == jid)
        if j["status"] in want:
            return j
        time.sleep(0.05)
    raise AssertionError(j)


def film(c, text="Câu một.\nCâu hai.\n\nCâu ba."):
    return c.post("/api/projects", json={"kind": "tulieu", "title": "Phim thử", "text": text}).json()["slug"]


def test_only_this_machine(web):
    assert web.get("/api/projects", headers={"host": "evil.example:8787"}).status_code == 403
    assert web.get("/api/projects", headers={"origin": "http://evil.example"}).status_code == 403
    assert web.post("/api/projects", json={"kind": "truyen", "title": "a"}, headers={"X-VF": ""}).status_code == 403


def test_paths_stay_inside_projects(web, tmp_path):
    (tmp_path / "bi_mat.wav").write_bytes(b"x"); (tmp_path / "ngoai").mkdir(); (tmp_path / "ngoai/loi.json").write_text("[]")
    (web.root / "lien_ket").symlink_to(tmp_path / "ngoai"); (web.root / "a.wav").symlink_to(tmp_path / "bi_mat.wav")
    for u in ("/media/%2e%2e/bi_mat.wav", "/media/a.wav", "/media/_studio/viec.json", "/api/p/lien_ket", "/api/p/%2e%2e", "/api/p/_giong"):
        assert web.get(u).status_code == 404, u
    r = web.post("/api/voices", json={"source": "../bi_mat.wav", "start": 0, "end": 5, "name": "a", "owner": "b", "consent": True})
    assert r.status_code == 404


def test_record_listen_select(web):
    s = film(web)
    assert web.post(f"/api/p/{s}/record", json={"mode": "thieu"}).status_code == 422      # chưa chọn giọng
    assert web.put(f"/api/p/{s}/config", json={"voice": "clone:khong"}).status_code == 422
    assert web.put(f"/api/p/{s}/config", json={"roles": {"Kim Ngọc": "co_san:A"}}).status_code == 422
    assert web.put(f"/api/p/{s}/config", json={"voice": "co_san:A"}).status_code == 200
    j = web.post(f"/api/p/{s}/record", json={"mode": "thieu"}).json()
    assert wait(web, j["id"])["done"] == 3
    v = web.get(f"/api/p/{s}").json()
    assert [x["tt"] for x in v["lines"]] == ["dat"] * 3 and [x["ch"] for x in v["lines"]] == [0, 0, 1]
    T = web.get(f"/api/p/{s}/takes/0000").json()
    assert len(T) == 2
    assert web.post(f"/api/p/{s}/takes/0000/select", json={"n": "002"}).status_code == 200
    assert web.post(f"/api/p/{s}/takes/0000/select", json={"n": "../1"}).status_code == 422
    r = web.get(f"/media/{s}/{T[0]['wav']}", headers={"Range": "bytes=0-9"})
    assert r.status_code == 206 and len(r.content) == 10
    assert web.post(f"/api/p/{s}/record", json={"mode": "thieu"}).status_code == 422      # đủ rồi


def test_conflict_and_locked(web):
    s = film(web); v = web.get(f"/api/p/{s}").json()
    (web.root / s / "loi.json").write_text(json.dumps([{"id": "0000", "ch": 0, "t": "Claude Code vừa sửa."}]))
    assert web.put(f"/api/p/{s}/lines", json={"etag": v["etag"], "lines": v["lines"]}).status_code == 409
    (web.root / s / "phim_ban_chot.mp4").write_bytes(b"")
    assert web.post(f"/api/p/{s}/record", json={"mode": "tat_ca"}).status_code == 423
    assert "Claude Code" in (web.root / s / "loi.json").read_text()


def test_story_and_bad_line(web):
    s = web.post("/api/projects", json={"kind": "truyen", "title": "Truyện Đêm", "text": "Chương 1: A\n\nMột câu.\n\n…\n\n[Mẹ] Về thôi."}).json()["slug"]
    assert s == "truyen_dem"
    web.put(f"/api/p/{s}/config", json={"voice": "co_san:A", "roles": {"Mẹ": "co_san:B"}})
    j = wait(web, web.post(f"/api/p/{s}/record", json={"mode": "tat_ca"}).json()["id"])
    assert len(j["errors"]) == 1                                                           # "…" lỗi riêng, các câu khác vẫn xong
    v = web.get(f"/api/p/{s}").json()
    assert [x["tt"] for x in v["lines"]] == ["dat", "dat", "chua", "dat"]
    giong = json.loads((web.root / s / f"giong/cau/{v['lines'][3]['id']}.json").read_text())["giong"]
    assert giong == "co_san:B"


def test_stop_keeps_old_takes_and_queue_continues(tmp_path, monkeypatch):
    monkeypatch.setenv("VF_VOICE_ENGINE", "dummy"); monkeypatch.setenv("VF_DUMMY_DELAY", "0.3")
    with TestClient(create_app(tmp_path, 8787), base_url="http://127.0.0.1:8787", headers=H) as c:
        s = film(c, "\n".join(f"Câu số {i}." for i in range(30)))
        c.put(f"/api/p/{s}/config", json={"voice": "co_san:A"})
        wait(c, c.post(f"/api/p/{s}/record", json={"ids": ["0000"]}).json()["id"])
        old = (tmp_path / s / "giong/cau/0000.wav").read_bytes()
        j = c.post(f"/api/p/{s}/record", json={"mode": "tat_ca"}).json()
        end = time.time() + 20
        while next(x for x in c.get("/api/status").json()["jobs"] if x["id"] == j["id"])["done"] < 1 and time.time() < end:
            time.sleep(0.02)
        c.post(f"/api/jobs/{j['id']}/stop")
        assert wait(c, j["id"], ("dung",))["done"] < 30
        assert (tmp_path / s / "giong/luot/0000/001.wav").read_bytes() == old or (tmp_path / s / "giong/luot/0000/002.wav").read_bytes() == old
        assert not list((tmp_path / s).rglob(".tam_*"))
        wait(c, c.post(f"/api/p/{s}/record", json={"ids": ["0005"]}).json()["id"])         # việc sau vẫn chạy


def test_interrupted_jobs_are_reported(tmp_path):
    q = Queue(tmp_path, start=False); q.add("thu", "x", "t", ids=["1"])
    assert Queue(tmp_path, start=False).list()[0]["status"] == "ngat"


def test_voice_library(web, tmp_path):
    f = tmp_path / "a.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=200:d=6", str(f)], check=True)
    r = web.post("/api/voices/source", files={"file": ("Giọng tôi.wav", f.read_bytes())}).json()
    assert 5.9 < r["seconds"] < 6.1
    assert web.post("/api/voices/source", files={"file": ("x.wav", b"khong phai am thanh")}).status_code == 422
    b = {"source": r["source"], "start": 0, "end": 5, "name": "Giọng tôi", "owner": "Tôi", "consent": False}
    assert web.post("/api/voices", json=b).status_code == 422
    v = web.post("/api/voices", json={**b, "consent": True}).json()
    j = web.post("/api/voices/try", json={"voice": v["ref"]}).json()
    wait(web, j["id"])
    assert web.get("/media/" + j["out"]).status_code == 200
    v2 = web.post("/api/voices", json={**b, "name": "Khác", "consent": True}).json()
    s = web.post("/api/projects", json={"kind": "tulieu", "title": "Phim A", "text": "Câu một."}).json()["slug"]; web.put(f"/api/p/{s}/config", json={"voice": v["ref"]})
    row = lambda r: next((x for x in web.get("/api/voices").json() if x["ref"] == r), None); assert row(v["ref"])["dung"] == [s] and row(v2["ref"])["dung"] == []
    drop = lambda r: web.delete(f"/api/voices/{r}").status_code
    add = web.app.state.queue.list; web.app.state.queue.list = lambda: [{"status": "cho", "kind": "thu", "project": s}]; assert drop(v["ref"]) == 409; web.app.state.queue.list = add
    assert drop("co_san:A") == 422 and drop("clone:..") == 422 and drop(v["ref"]) == 200 and row(v["ref"]) is None and drop(v["ref"]) == 422
    assert web.get("/media/" + v["wav"]).status_code == 404 and web.get("/media/" + j["out"]).status_code == 404 and web.get("/media/" + r["source"]).status_code == 200      # file nguồn còn giọng khác dùng
    assert drop(v2["ref"]) == 200 and web.get("/media/" + r["source"]).status_code == 404


# ---------- truyện audio trọn gói ----------
TALE = "Chương 1: Bến sông\n\nNăm 1945, An mới 7 tuổi.\n\n“Về ăn cơm thôi con!”\n\nChương 2: Trở về\n\nAn trở về làng cũ."


@pytest.fixture
def tale(web):
    s = web.post("/api/projects", json={"kind": "truyen", "title": "Bến sông", "text": TALE}).json()["slug"]
    y = web.root / s / "project.yaml"; y.write_text(y.read_text() + "video: {width: 320, height: 180}\n")
    web.put(f"/api/p/{s}/config", json={"voice": "co_san:A"})
    return s


def run_job(c, s, **b):
    r = c.post(f"/api/p/{s}/viec", json=b); assert r.status_code == 202, r.text
    return [wait(c, j["id"], sec=90) for j in r.json()]


def test_story_from_text_to_published_video(web, tale):
    s = tale; view = lambda: web.get(f"/api/p/{s}/dung").json()
    run_job(web, s, kind="vai")
    L = web.get(f"/api/p/{s}").json()["lines"]
    assert [x["role"] for x in L] == ["narrator", "narrator", "Mẹ", "narrator", "narrator"]
    assert web.put(f"/api/p/{s}/vai", json={"roles": {L[2]["id"]: "Bà"}}).json() == {"n": 1}
    r = web.post(f"/api/p/{s}/viec", json={"kind": "xuat"}); assert r.status_code == 422 and "5 câu" in r.json()["detail"]
    wait(web, web.post(f"/api/p/{s}/record", json={"mode": "thieu"}).json()["id"])
    assert run_job(web, s, kind="anh")[0]["total"] == 2 and all(p["file"] and p["prompt"] for p in view()["pics"]["ch"].values())
    assert web.post(f"/api/p/{s}/viec", json={"kind": "anh"}).status_code == 422                     # đủ ảnh
    run_job(web, s, kind="nhac", mood="calm")
    assert len(view()["settings"]["nhac"]["files"]) == 1
    assert web.put(f"/api/p/{s}/dung", json={"nen": {"kieu": "ve"}}).status_code == 200
    run_job(web, s, kind="xem_thu"); assert view()["xem_thu"]
    assert [j["title"] for j in run_job(web, s, kind="xuat", tap=1, name="Bến")] == ["Xuất Bến – Tập 1", "Xuất Bến – Tập 2"]
    run_job(web, s, kind="dang"); v = view()
    assert [x["n"] for x in v["versions"]] == [2, 1] and v["publish"]["title"] == "Tiêu đề thử"
    t = web.get(f"/api/p/{s}/dang/2").json(); assert "ảnh minh hoạ và nhạc nền trong video được tạo bằng AI" in t["description"]
    for f in (v["versions"][0]["file"], v["versions"][0]["srt"]):
        assert web.get(f"/media/{s}/{f}").status_code == 200
    assert web.post(f"/api/p/{s}/chot", json={"n": 2, "da_nghe": False}).status_code == 422
    c = web.post(f"/api/p/{s}/ban_sao").json()["slug"]; assert web.get(f"/api/p/{c}/dung").json()["versions"] == []


def test_story_uploads_and_convert(web, tale, tmp_path):
    f, g = tmp_path / "a.mp3", tmp_path / "b.png"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=200:d=6", str(f)], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=red:s=64x36", "-frames:v", "1", str(g)], check=True)
    up = lambda k, name, raw: web.post(f"/api/p/{tale}/file/{k}", files={"file": (name, raw)}).status_code
    assert up("nhac", "../Nhạc.mp3", f.read_bytes()) == 201 and up("nen", "nền.png", g.read_bytes()) == 201
    assert up("nhac", "x.mp3", b"rac") == 422 and up("nen", "x.svg", b"<svg/>") == 422 and up("giong", "a.mp3", f.read_bytes()) == 404
    a = web.get(f"/api/p/{tale}/dung").json()
    assert len(a["assets"]["nhac"]) == len(a["assets"]["nen"]) == 1 and a["settings"]["nhac"]["files"] == a["assets"]["nhac"]
    (web.root / tale / a["assets"]["nhac"][0]).unlink()
    assert web.get(f"/api/p/{tale}/dung").json()["settings"]["nhac"]["files"] == []
    assert web.put(f"/api/p/{tale}/dung", json={"nhac": {"files": ["../../x.mp3"]}}).status_code == 422
    assert web.post("/api/convert", files={"file": ("a.txt", "\ufeffXin chào".encode())}).json() == {"text": "Xin chào"}
    assert web.post("/api/convert", files={"file": ("a.docx", b"rac")}).status_code == 422
    film_slug = film(web); assert web.get(f"/api/p/{film_slug}/dung").status_code == 404


def test_stop_kills_children(tmp_path, monkeypatch):
    """Dừng việc phải tắt cả tiến trình con (ffmpeg, Ollama), kể cả đứa bỏ qua SIGTERM."""
    import signal, sys
    from vf.ui import jobs
    p = subprocess.Popen([sys.executable, "-c", "import subprocess,sys;c=subprocess.Popen(['bash','-c','trap \"\" TERM;echo $$;while :;do sleep 1;done']);c.wait()"],
                         stdout=subprocess.PIPE, text=True, start_new_session=True)
    child = int(p.stdout.readline()); q = Queue(tmp_path, start=False); q.proc = p; q._kill()
    for _ in range(50):
        try:
            os.kill(child, 0); time.sleep(0.05)
            if open(f"/proc/{child}/stat").read().split()[2] == "Z":
                break
        except (ProcessLookupError, FileNotFoundError):
            break
    else:
        raise AssertionError("tiến trình con còn sống")


def test_changing_lane_restarts_the_worker(web, tale):
    q = web.app.state.queue
    wait(web, web.post(f"/api/p/{tale}/record", json={"mode": "thieu"}).json()["id"]); a = q.proc.pid
    run_job(web, tale, kind="xem_thu"); assert q.proc.pid == a                                      # xuất không cần GPU: giữ model giọng
    run_job(web, tale, kind="nhac"); assert q.proc.pid != a and q.lane == "nhac"


def test_film_by_api(web, monkeypatch):
    s = film(web, "Trống dồn dập vang lên.\nNgười dân kéo về.\n\nMùa thu tới."); web.put(f"/api/p/{s}/config", json={"voice": "co_san:A"})
    u = f"/api/p/{s}/phim"; v = web.get(u).json(); assert v["bad"] and v["moc"] is None and not v["nhap_duoc"]
    assert web.post(u + "/viec", json={"kind": "xuat"}).status_code == 422 and web.post(u + "/viec", json={"kind": "tai", "link": "https://a.b/c"}).status_code == 422
    wait(web, web.post(f"/api/p/{s}/record", json={"mode": "thieu"}).json()["id"])
    clip, tone = web.root / "a.mp4", web.root / "b.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=24:d=30", str(clip)], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=220:d=15", str(tone)], check=True)
    up = lambda kind, p: web.post(f"{u}/file/{kind}", files={"file": (p.name, p.read_bytes())})
    k = up("nguon", clip).json()["nguon"]; m = up("nhac", tone).json()["file"]; assert up("nguon", tone).status_code == 422 and up("la", tone).status_code == 404
    g = web.post(u + "/do_hoa", json={"ten": "Số", "canh": {"type": "title", "data": {"title": "774%"}}}).json()["nguon"]; assert web.post(u + "/do_hoa", json={"ten": "Số", "canh": {"type": "scene3d"}}).status_code == 422
    e = web.get(u).json()["etag"]; body = {"etag": e, "sua": {"canh": {"0000": [{"nguon": k, "p": 0}], "0100": [{"nguon": g, "p": 0}]}, "nhac": {"0": {"file": m}}, "nguon": {k: {"ghi": "Của tôi"}}}}
    assert web.put(u, json=body).status_code == 200 and web.put(u, json=body).status_code == 409
    assert web.get(u + "/khung", params={"nguon": k, "giay": 3}).headers["content-type"] == "image/jpeg" and web.get(u + "/khung", params={"nguon": "x"}).status_code == 404
    v = web.get(u).json(); assert not v["bad"] and v["moc"]["T"] > 3
    j = wait(web, web.post(u + "/viec", json={"kind": "xuat"}).json()["id"], sec=60); n = j["res"]["n"]; v = web.get(u).json()["versions"][0]
    assert n == 1 and v["ca_phim"] and all(x["ok"] for x in v["do"]), v["do"]
    assert web.post(f"/api/p/{s}/chot", json={"n": n, "da_nghe": True}).status_code == 200
    assert web.put(u, json={"etag": "", "sua": {}}).status_code == 423 and web.get(u).json()["locked"]
    assert web.post(f"/api/p/{s}/ban_sao").status_code == 201


def test_old_film_is_only_read(web):
    s = film(web); (web.root / s / "cong_cu").mkdir(); (web.root / s / "cong_cu/kich_hinh.py").write_text("N={}")
    before = sorted(p.name for p in (web.root / s).rglob("*")); assert web.get(f"/api/p/{s}/phim").json()["nhap_duoc"]
    assert sorted(p.name for p in (web.root / s).rglob("*")) == before


def test_help_names_real_buttons():
    """Nút đổi tên mà hướng dẫn chưa đổi thì báo."""
    import re
    from pathlib import Path
    ui = Path(__file__).resolve().parents[1] / "vf/ui"; T = (ui / "static/help.js").read_text()
    rest = "".join(f.read_text() for f in [*ui.glob("static/*.js"), *ui.glob("*.py")] if f.name != "help.js")
    names = set(re.findall(r"“([^”]+)”", T.split("export function")[0])) - {"…", "Chương 1: Bến sông"}
    assert len(names) > 25 and [n for n in names if n not in rest] == []
