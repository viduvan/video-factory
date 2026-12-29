"""Thu truyện theo lô: đúng câu, đúng giọng, câu kém được đọc lại, lô hỏng vẫn xong."""
import json, shutil
import pytest
from test_studio import tale  # noqa: F401
from vf.story import studio
from vf.ui import worker
from vf.voice.engine import DummyEngine, share, windows
from vf.voice.record import record_batch
from vf.voice.store import Store


class Spy(DummyEngine):
    def __init__(self, bad=(), crash=False):
        self.bad, self.crash, self.calls = dict(bad), crash, []

    def read_many(self, texts, voice, wavs):
        self.calls.append((voice.get("voice"), len(texts)))
        if self.crash:
            raise RuntimeError("CUDA out of memory")
        super().read_many(texts, voice, wavs)

    def hear(self, wav, expected):
        for k in self.bad:
            if k in expected and self.bad[k] > 0:
                self.bad[k] -= 1; return "zzz", []
        return expected, []


def test_windows_and_share():
    assert windows([10, 10, 10, 40, 5, 5]) == [[0, 1], [2], [3], [4, 5]]
    got = share([(0.1, 0.5, " một"), (0.6, 1.2, " hai"), (1.55, 2.0, " ba")], [(0, 1), (1.6, 2.6)])
    assert got == [("một hai", [[0.1, 0.5, " một"], [0.6, 1.0, " hai"]]), ("ba", [[0.0, 0.4, " ba"]])]


def test_only_weak_lines_are_read_again(tale):
    s = Store(tale); L = s.lines(); e = Spy({"Năm 1945": 2})                    # hỏng cả khi nghe chung lẫn nghe riêng ở lượt 1
    r = {x["id"]: x for x in record_batch(s, L, e, {}, ref="co_san:A")}
    assert set(r) == {x["id"] for x in L} and [n for _, n in e.calls] == [len(L), 1]
    weak = next(x["id"] for x in L if "1945" in x["t"])
    assert [len(s.takes(x["id"])) for x in L] == [2 if x["id"] == weak else 1 for x in L] and r[weak]["luot"] == "002"


def test_bad_shared_listening_is_checked_alone(tale):
    s = Store(tale); L = s.lines(); e = Spy({"Năm 1945": 1})                    # chỉ sót khi nghe chung
    assert all(x["diem"] == 1 for x in record_batch(s, L, e, {})) and len(e.calls) == 1


def run_worker(tale, engine, kind="nhanh", **job):
    s = Store(tale); out = []; f = worker._quick if kind == "nhanh" else worker._record
    job = {"project": tale.name, "ids": [x["id"] for x in studio.todo(s)], "loai": "am_thanh", **job}
    return f(tale.parent, job, engine, lambda **k: out.append(k)), out


def test_each_batch_has_one_voice_and_crash_falls_back(tale):
    Store(tale).save_config({"voice": "co_san:A", "roles": {"Bố": "co_san:B"}})
    e = Spy(); _, out = run_worker(tale, e, "thu")
    assert [v for v, _ in e.calls] == ["A", "B"] and len(out) == 7 and not studio.todo(Store(tale))
    shutil.rmtree(tale / "giong/cau"); e = Spy(crash=True); _, out = run_worker(tale, e, "thu")
    assert len(out) == 7 and not any(x.get("error") for x in out) and not studio.todo(Store(tale))


def test_quick_makes_file_or_stops_for_the_user(tale):
    s = Store(tale); s.save_config({"voice": "co_san:A"}); studio.save_settings(s, {"nen": {"kieu": "ve"}})
    with pytest.raises(ValueError, match="1 câu khớp thấp"):
        run_worker(tale, Spy({"Năm 1945": 99}))
    assert not studio.versions(s)
    weak = studio.doubtful(s)[0]["id"]; s.set_heard(weak, True)
    res, out = run_worker(tale, None, loai="video")                              # đã thu đủ: không cần máy đọc, không chờ ảnh AI
    v = studio.versions(s)[0]
    assert res["res"]["n"] == v["n"] and v["loai"] == "video" and not v["ai"]["anh"] and out[-1]["done"] <= out[-1]["total"]
    assert json.loads((tale / "dung.json").read_text())["nen"]["kieu"] == "ve"      # không đổi cài đặt của người dùng


def test_quick_through_queue(tmp_path, monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from test_ui import H, wait
    from vf.ui.server import create_app
    monkeypatch.setenv("VF_VOICE_ENGINE", "dummy")
    with TestClient(create_app(tmp_path, 8787), base_url="http://127.0.0.1:8787", headers=H) as c:
        s = c.post("/api/projects", json={"kind": "truyen", "title": "Nhanh", "text": "Câu một.\n\nCâu hai."}).json()["slug"]; u = f"/api/p/{s}"
        body = {"kind": "nhanh", "loai": "am_thanh"}
        assert c.post(u + "/viec", json=body).status_code == 422                 # chưa chọn giọng
        c.put(u + "/config", json={"voice": "co_san:A"})
        j = wait(c, c.post(u + "/viec", json=body).json()[0]["id"], sec=60)
        assert j["done"] == j["total"] == 7 and c.get(f"{u}/dung").json()["versions"][0]["n"] == j["res"]["n"]
