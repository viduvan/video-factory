"""The reviewer must tell the LLM exactly which result ids to return (Qwen3 answered per chapter instead of per criterion)."""
import json
from types import SimpleNamespace as N
from vf.agents.base import Criterion as C
from vf.agents.reviewer import Reviewer
from vf.core.llm import FakeLLM


def _review(handler):
    crits = [C("fit", "Prompt khớp chương", judge="reviewer"), C("honest", "Không bịa", judge="reviewer")]
    return Reviewer().review(crits, N(artifacts={}, metrics={"chapters": 3}), N(llm=FakeLLM(handler=handler)))


def test_prompt_ends_with_one_result_per_criterion():
    seen = {}
    def handler(system, user):
        seen["last"] = user.strip().splitlines()[-1]
        return json.dumps({"results": [{"id": i, "passed": True, "reason": "ok"} for i in ("fit", "honest")]})
    out = _review(handler)
    assert [r["id"] for r in json.loads(seen["last"].replace("true|false", "true"))["results"]] == ["fit", "honest"]
    assert out["fit"]["passed"] and out["honest"]["passed"]


def test_unknown_ids_never_count_as_a_pass():
    out = _review(lambda s, u: json.dumps({"results": [{"id": "chapter_0", "passed": True, "reason": "ok"}]}))
    assert not out["fit"]["passed"] and not out["honest"]["passed"]


def test_quoted_false_is_not_a_pass():
    out = _review(lambda s, u: json.dumps({"results": [{"id": "fit", "passed": "false"}, {"id": "honest", "passed": True}]}))
    assert not out["fit"]["passed"] and out["honest"]["passed"]
