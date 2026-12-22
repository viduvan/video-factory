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


def _story_handler(system, user):
    if "đạo diễn" in system:
        ids = [l.split(":")[0] for l in user.splitlines() if l.startswith("c")]
        return json.dumps({"items": [{"id": i, "role": "narrator", "emotion": "bình thường"} for i in ids]})
    if "biên tập viên YouTube" in system:
        return json.dumps({"title": "Cậu Bé Bên Sông", "description": "Truyện về An.", "tags": ["truyện"], "hashtags": ["Truyen"]})
    if "image model" in system:
        return json.dumps({"items": [{"chapter": i, "prompt": f"riverside village scene {i}"} for i in range(3)]})
    return json.dumps({"results": [{"id": k, "passed": True, "reason": "ok"} for k in ("honest", "consistency", "fit")]})


def test_story_with_generated_music_and_images(story_proj):
    import yaml
    from vf.agents.runner import build
    cfg = yaml.safe_load(story_proj.read_text())
    cfg["music"] = {"generator": "dummy", "mood": "story", "track_len": 20}
    cfg["story"]["image_engine"] = "dummy"
    story_proj.write_text(yaml.safe_dump(cfg, allow_unicode=True))
    res = build(story_proj, llm=FakeLLM(handler=_story_handler), auto_approve=True).run()
    assert all(v.startswith("done") for v in res.values()), res
    out = story_proj.parent / "out"
    ill = json.loads((out / "illustrations.json").read_text())
    assert len(ill) == 3 and all(Path(i["image"]).exists() for i in ill)
    st = json.loads((out / "run_state.json").read_text())
    assert st["reports"]["edit"]["metrics"]["visual"] == "chapter_images"
    assert st["reports"]["music"]["metrics"]["tracks"] >= 1


def test_docu_agents_e2e(docu_proj):
    from vf.agents.runner import build
    from tests.conftest import make_clip
    d = docu_proj.parent
    (d / "research").mkdir(exist_ok=True)
    (d / "research" / "notes.md").write_text("Tháng 3/1907 Lương Văn Can mở trường tại 4 Hàng Đào.")
    facts = [{"claim": f"Dữ kiện {i}", "source": "notes.md", "quote": "…", "uncertain": False} for i in range(9)]
    scenes = {"title": "Thử", "bible": {"characters": {}, "places": {}, "style": "sepia"},
              "scenes": [{"id": f"S{i:02d}", "mood": "hopeful", "veo_prompt": "x",
                          "narration": [{"text": f"Lời dẫn cảnh {i}.", "at": 0.3}], "onscreen": [], "dialog": []} for i in range(1, 25)]}

    def handler(system, user):
        if "nghiên cứu lịch sử" in system:
            return json.dumps({"facts": facts})
        if "biên kịch" in system:
            return json.dumps(scenes, ensure_ascii=False)
        if "Dịch sang tiếng Anh" in system:
            keys = [l.split(": ")[0] for l in user.splitlines() if "|" in l]
            return json.dumps({"items": [{"key": k, "en": "Narration."} for k in keys]})
        return json.dumps({"results": [{"id": k, "passed": True, "reason": "ok"}
                                       for k in ("faithful", "only_facts", "northern", "accurate")]})
    for i in range(1, 25):
        make_clip(d / "clips" / f"S{i:02d}.mp4", "teal", dur=8)
    res = build(docu_proj, llm=FakeLLM(handler=handler), auto_approve=True).run()
    assert all(v.startswith("done") for v in res.values()), res
    assert (d / "out" / "demo_docu_vi.mp4").exists() and (d / "out" / "veo_prompts.txt").exists()


def test_aistudio_inbox_flow(story_proj, tmp_path):
    """voice=aistudio → task waits with a request list; files dropped in tts_inbox → run again → done."""
    import yaml, subprocess
    from vf.agents.runner import build
    cfg = yaml.safe_load(story_proj.read_text())
    cfg["tts"]["narrator"] = {"provider": "aistudio", "voice": "Riko", "style": "giọng Bắc"}
    cfg["tts"]["cast"] = {}
    story_proj.write_text(yaml.safe_dump(cfg, allow_unicode=True))
    res = build(story_proj, llm=FakeLLM(handler=_story_handler), auto_approve=True).run()
    assert "waiting_human" in res["voice"]
    inbox = story_proj.parent / "tts_inbox"
    reqs = [json.loads(l) for l in (inbox / "_requests.jsonl").read_text().splitlines()]
    assert reqs and all(r["style"] == "giọng Bắc" for r in reqs)
    for r in reqs:   # simulate Claude saving AI Studio downloads
        dur = max(1.0, len(r["text"]) / 14)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=f=180:d={dur}", "-af", "volume=0.3",
                        str(inbox / f"{r['id']}.wav")], check=True)
    res = build(story_proj, llm=FakeLLM(handler=_story_handler), auto_approve=True).run()
    assert all(v.startswith("done") for v in res.values()), res


def test_fallback_chain_ratelimited(tmp_path):
    from vf.core.tts import TTSService, Line, RateLimited
    from vf.core.tts.base import register, TTSProvider
    from vf.core.cache import Cache
    from vf.config import TTSCfg, VoiceCfg

    @register
    class _Busy(TTSProvider):
        name = "t_busy"
        def synthesize(self, req, out):
            raise RateLimited("429")
    svc = TTSService(TTSCfg(narrator=VoiceCfg(provider="t_busy,dummy")), Cache(tmp_path))
    r = svc.render_one(Line("x1", "Xin chào các bạn, đây là thử nghiệm dự phòng."))
    assert r.duration > 1
