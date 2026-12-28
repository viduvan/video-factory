"""Người dùng trả về vài lần rồi duyệt: mỗi lần chạy lại đều đi từ bản đầu, nên mọi quyết định cũ phải còn hiệu lực."""
import json
import pytest
from vf.agents import runner
from vf.agents.base import Context, Criterion, Report, Task
from vf.agents.orchestrator import Orchestrator


class Agent:
    name = "viet"

    def run(self, t, ctx):
        f = ctx.out / "bai.txt"; f.write_text(f"bản {len(t.feedback) + 1}", encoding="utf-8")
        return Report(t.id, "viet", artifacts={"bai": str(f)})


@pytest.fixture
def go(tmp_path, monkeypatch):
    (tmp_path / "project.yaml").write_text("name: thu\ntype: docu\nout_dir: .\n", encoding="utf-8")
    monkeypatch.setattr("vf.agents.orchestrator.get_agent", lambda n: Agent())

    def run():
        o = Orchestrator(Context(None, tmp_path, None, None), [Task("a", "viet", "Viết", criteria=[Criterion("ok", "Người dùng duyệt", judge="human")])], runner.file_gate(tmp_path))
        o.run(); return o.tasks["a"].status, (tmp_path / "bai.txt").read_text(encoding="utf-8")
    run.decide = lambda ok, note="": runner.decide(tmp_path / "project.yaml", ok, note); run.dir = tmp_path
    return run


def test_approval_after_sending_back_is_kept(go):
    assert go() == ("waiting_human", "bản 1"); go.decide(False, "sửa ngày")
    assert go() == ("waiting_human", "bản 2"); go.decide(True)
    assert go() == ("done", "bản 2") and go() == ("done", "bản 2")


def test_user_may_send_back_more_often_than_the_attempt_limit(go):
    for i in range(1, 7):
        assert go() == ("waiting_human", f"bản {i}"); go.decide(False, f"sửa lần {i}")
    assert go() == ("waiting_human", "bản 7"); go.decide(True); assert go() == ("done", "bản 7")


def test_changing_the_decision_on_one_version(go):
    go(); go.decide(True); go.decide(False, "đổi ý"); a = json.loads((go.dir / "approvals.json").read_text())["a"]
    assert a["ok"] is False and "truoc" not in a


def test_agent_that_ignores_the_note_stops(go, monkeypatch):
    go(); go.decide(False, "sửa"); monkeypatch.setattr(Agent, "run", lambda s, t, ctx: Report(t.id, "viet", artifacts={"bai": str(ctx.out / "bai.txt")}))
    assert go()[0] == "failed"
