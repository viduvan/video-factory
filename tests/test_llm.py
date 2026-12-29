import io, json
import pytest
from vf.core import llm


def answers(monkeypatch, *res):
    sent, left = [], list(res)
    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda req, timeout=0: (sent.append(json.loads(req.data)), io.BytesIO(json.dumps(left.pop(0)).encode()))[1])
    return sent


def reply(text, why="stop"):
    return {"message": {"content": text}, "done_reason": why}


def test_endless_answer_is_cut_and_asked_again(monkeypatch):
    sent = answers(monkeypatch, reply('{"a": [1, 1, 1', "length"), reply('{"a": 1}'))
    assert llm.OllamaLLM("m", num_ctx=8192).chat_json("s", "u") == {"a": 1}
    assert 1024 <= sent[0]["options"]["num_predict"] <= 8192 and sent[1]["messages"][1]["content"] != "u"


def test_endless_answer_is_never_returned_as_text(monkeypatch):
    answers(monkeypatch, reply("la la la", "length"))
    with pytest.raises(llm.TooLong):
        llm.OllamaLLM("m").chat("s", "u")


def test_gives_up_after_three_endless_answers(monkeypatch):
    answers(monkeypatch, *[reply("x", "length")] * 3)
    with pytest.raises(ValueError):
        llm.OllamaLLM("m").chat_json("s", "u")


def test_answer_shape_and_limit_are_sent(monkeypatch):
    sent = answers(monkeypatch, reply("x", "length"), reply('{"a": 1}')); shape = {"type": "object"}
    llm.OllamaLLM("m").chat_json("s", "u", shape=shape, most=100)
    assert [x["format"] for x in sent] == [shape] * 2 and [x["options"]["num_predict"] for x in sent] == [100, 200]     # hỏi lại thì cho viết dài hơn


def test_model_stays_loaded_until_another_needs_the_card(monkeypatch):
    from vf.core import gpu
    sent = answers(monkeypatch, reply("a"), reply("b"), {}); m = llm.OllamaLLM("m")
    m.chat("s", "u"); m.chat("s", "u")
    assert all(x["keep_alive"] == "5m" for x in sent)
    with gpu.slot("vieneu"):
        assert sent[-1]["keep_alive"] == 0 and len(sent) == 3


def test_uses_the_other_size_when_the_server_lacks_one():
    assert llm.pick("qwen3:8b", ["qwen3:14b", "x"]) == "qwen3:14b" and llm.pick("qwen3:8b", ["x"]) == "qwen3:8b" and llm.pick("a", None) == "a"


def test_docu_gets_room_for_a_whole_script(docu_proj, story_proj):
    from vf.config import load
    docu, story = load(docu_proj).llm, load(story_proj).llm
    assert (docu.model, docu.num_ctx) == ("qwen3:8b", 16384) and (story.model, story.num_ctx) == ("qwen3:8b", 8192)


def test_docu_script_shape_matches_the_schema():
    from vf.agents.docu_agents import script_shape
    from vf.docu.schema import Script
    scene = script_shape(30)["properties"]["scenes"]
    assert (scene["minItems"], scene["maxItems"]) == (1, 30)          # ép đủ số cảnh thì model lặp cảnh
    assert set(scene["items"]["properties"]) <= set(Script.model_fields["scenes"].annotation.__args__[0].model_fields)
    assert scene["items"]["properties"]["onscreen"]["items"]["type"] == "object"      # 8B từng viết chuỗi trần ở đây


def test_copied_scenes_are_dropped():
    from vf.agents.docu_agents import once
    from vf.docu.schema import Scene
    a, b, still = Scene(id="S1", narration=[{"text": "Một"}]), Scene(id="S2", narration=[{"text": "Hai"}]), Scene(id="S3")
    assert once([a, b, still, a.model_copy(update={"id": "S4"}), still]) == [a, b, still, still]
