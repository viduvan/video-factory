import json
from pathlib import Path
from vf.agents.base import Agent, Task, Criterion as C, Context, register
from vf.agents.orchestrator import Orchestrator
from vf.core.llm import FakeLLM


@register
class _Writer(Agent):
    name = "t_writer"
    def run(self, task, ctx):
        ctx.state["draft"] = "v%d" % task.attempt
        return self.report(task, metrics={"quality": task.attempt})


@register
class _Checker(Agent):
    name = "t_checker"
    def run(self, task, ctx):
        q = int(ctx.state["draft"][1:])
        return self.report(task, metrics={"q": q, "rework_evidence": {"bad_ids": ["x"]}})


def _ctx(tmp_path, llm=None):
    return Context(proj=None, out=tmp_path, cache=None, llm=llm)


def test_rework_upstream_until_pass(tmp_path):
    tasks = [Task("write", "t_writer", "viết", max_attempts=4),
             Task("check", "t_checker", "kiểm", depends_on=["write"], max_attempts=5,
                  criteria=[C("q3", "chất lượng ≥ 3", rework="write", check=lambda r, c: r.metrics["q"] >= 3)])]
    res = Orchestrator(_ctx(tmp_path), tasks).run()
    assert res["write"].startswith("done") and "lần 3" in res["write"]
    assert tasks[0].inputs["rework_evidence"]["bad_ids"] == ["x"]
    log = [json.loads(l) for l in (tmp_path / "agent_log.jsonl").read_text().splitlines()]
    assert sum(e["type"] == "reject" for e in log) == 2


def test_give_up_after_max_attempts(tmp_path):
    tasks = [Task("write", "t_writer", "viết", max_attempts=2),
             Task("check", "t_checker", "kiểm", depends_on=["write"],
                  criteria=[C("q9", "chất lượng ≥ 9", rework="write", check=lambda r, c: r.metrics["q"] >= 9)])]
    res = Orchestrator(_ctx(tmp_path), tasks).run()
    assert res["write"].startswith("failed")


def test_reviewer_and_human_gate(tmp_path):
    ok = '{"results":[{"id":"style","passed":true,"reason":"ok"}]}'
    llm = FakeLLM(queue=['{"results":[{"id":"style","passed":false,"reason":"cứng","fix":"viết mềm hơn"}]}'],
                  handler=lambda s, u: ok)
    tasks = [Task("write", "t_writer", "viết", criteria=[C("style", "văn mềm mại", judge="reviewer"),
                                                         C("ok", "người duyệt", judge="human")])]
    o = Orchestrator(_ctx(tmp_path, llm), tasks, human_gate=lambda t, r, c: None)
    res = o.run()
    assert "waiting_human" in res["write"] and "viết mềm hơn" in tasks[0].feedback[0]
    o.human_gate = lambda t, r, c: (True, "ok")
    tasks[0].status = "pending"; tasks[0].attempt = 0
    assert o.run()["write"].startswith("done")


def test_story_agents_e2e(story_proj):
    from vf.agents.runner import build
    def handler(system, user):
        if "đạo diễn" in system:
            ids = [l.split(":")[0] for l in user.splitlines() if l.startswith("c")]
            return json.dumps({"items": [{"id": i, "role": "narrator", "emotion": "bình thường"} for i in ids]})
        if "biên tập viên YouTube" in system:
            return json.dumps({"title": "Cậu Bé Bên Sông | Truyện Đêm Khuya", "description": "Truyện về An.",
                               "tags": ["truyện", "audio truyện"], "hashtags": ["Truyen"]})
        return json.dumps({"results": [{"id": "honest", "passed": True, "reason": "ok"},
                                       {"id": "consistency", "passed": True, "reason": "ok"}]})
    orch = build(story_proj, llm=FakeLLM(handler=handler), auto_approve=True)
    res = orch.run()
    assert all(v.startswith("done") for v in res.values()), res
    out = story_proj.parent / "out"
    meta = json.loads((out / "youtube_metadata.json").read_text())
    assert meta["title"].startswith("Cậu Bé") and len(meta["chapters"]) == 3
