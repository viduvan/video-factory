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
