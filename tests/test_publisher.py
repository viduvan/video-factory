"""Publisher: tags written by the LLM are cut to the limits, and the project folder name never reaches the LLM."""
import json
from types import SimpleNamespace as N
from vf.agents.base import Task
from vf.agents.story_agents import PublisherAgent, trim_tags
from vf.config import PublishCfg
from vf.core.llm import FakeLLM


def test_trim_tags_limits_order_and_duplicates():
    tags = trim_tags(["Truyện ngắn", " truyện NGẮN ", "", None] + [f"thẻ số {i} khá là dài dòng" for i in range(40)])
    assert tags[:2] == ["Truyện ngắn", "thẻ số 0 khá là dài dòng"]
    assert len(tags) <= 18 and sum(len(t) + 1 for t in tags) <= 450


def test_publisher_trims_llm_tags_and_hides_project_name(tmp_path):
    seen = []
    def handler(system, user):
        seen.append(user)
        return json.dumps({"title": "Cậu Bé Bên Sông", "description": "Truyện về An.", "tags": [f"thẻ {i}" for i in range(44)], "hashtags": ["Truyen"]})
    ctx = N(proj=N(name="story_demo_flux", publish=PublishCfg(title="Cậu Bé Bên Sông")), llm=FakeLLM(handler=handler), out=tmp_path,
            state={"lines": [N(text="Ngày xưa có cậu bé An.")], "chapters": ["Chương 1"], "chapter_marks": []})
    rep = PublisherAgent().run(Task("publish", "publisher", "viết"), ctx)
    assert rep.metrics["tags_len"] <= 450
    assert "story_demo_flux" not in seen[0]


def test_reviewer_gets_the_story_text_as_evidence(tmp_path):
    (tmp_path / "lines.jsonl").write_text('{"text": "Ngày xưa có cậu bé An."}', encoding="utf-8")
    ctx = N(proj=N(name="x", publish=PublishCfg(title="Cậu Bé Bên Sông")), llm=None, out=tmp_path, state={})
    rep = PublisherAgent().run(Task("publish", "publisher", "viết"), ctx)
    assert rep.artifacts["story_text"] == str(tmp_path / "lines.jsonl")
