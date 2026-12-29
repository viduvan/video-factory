"""Local LLM client (Ollama HTTP API, no extra deps). Default model: qwen3:8b."""
from __future__ import annotations
import json, os, re, urllib.request
from abc import ABC, abstractmethod
from . import gpu
from .log import get

log = get("vf.llm")


class TooLong(ValueError):
    """The model kept writing until it ran out of room: usually it is repeating itself."""


class LLM(ABC):
    @abstractmethod
    def chat(self, system: str, user: str, json_mode: bool | dict = False, temperature: float = 0.4, most: int = 0) -> str:
        """json_mode: True for any JSON, or a JSON schema the answer must follow. most: token limit, 0 = whatever fits."""

    def chat_json(self, system: str, user: str, temperature: float = 0.2, retries: int = 2, shape: dict | None = None, most: int = 0):
        last = ""
        for k in range(retries + 1):
            try:
                last = self.chat(system, user, json_mode=shape or True, temperature=temperature, most=most * (k + 1))
                return json.loads(_strip(last))
            except (json.JSONDecodeError, TooLong) as e:
                last = last or str(e)
                user = user + "\n\nChỉ trả về JSON hợp lệ, không giải thích."
        raise ValueError(f"LLM did not return valid JSON: {last[:300]}")


def an_object(props: dict) -> dict:
    return {"type": "object", "properties": props, "required": list(props)}


def a_list(item: dict, most: int, least: int = 0) -> dict:
    return {"type": "array", "items": item, "minItems": least, "maxItems": most}


def _strip(s: str) -> str:
    s = re.sub(r"<think>.*?</think>", "", s, flags=re.S).strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", s, re.S)
    return m.group(1) if m else s


class OllamaLLM(LLM):
    def __init__(self, model: str | None = None, host: str | None = None, keep_alive: str | int = "5m",
                 num_ctx: int = 8192, think: bool = False):
        self.model = model or os.environ.get("VF_LLM_MODEL", "qwen3:8b")
        self.host = (host or os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")).rstrip("/")
        self.keep_alive, self.num_ctx, self.think = keep_alive, num_ctx, think

    def chat(self, system, user, json_mode=False, temperature=0.4, most=0):
        room = max(1024, self.num_ctx - len(system + user) // 4)      # without a limit a repeating model writes until the HTTP timeout
        room = min(room, most or room)
        body = {"model": self.model, "stream": False, "keep_alive": self.keep_alive, "think": self.think,
                "options": {"temperature": temperature, "num_ctx": self.num_ctx, "num_predict": room},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if json_mode:
            body["format"] = json_mode if isinstance(json_mode, dict) else "json"
        req = urllib.request.Request(f"{self.host}/api/chat", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with gpu.slot("ollama", self.unload):                          # stays loaded until another heavy model needs the card
            with urllib.request.urlopen(req, timeout=600) as r:
                res = json.loads(r.read())
        n = 1e9; log.info("%s: %s token vào, %s token ra, nạp %.1f s, viết %.1f s", self.model, res.get("prompt_eval_count"), res.get("eval_count"),
                          res.get("load_duration", 0) / n, res.get("eval_duration", 0) / n)
        if res.get("done_reason") == "length":
            raise TooLong(f"LLM viết quá {room} token mà chưa xong")
        return _strip(res["message"]["content"])

    def unload(self):
        """Free VRAM before a GPU-heavy agent (TTS/FLUX/Wan) runs."""
        body = {"model": self.model, "keep_alive": 0, "prompt": ""}
        req = urllib.request.Request(f"{self.host}/api/generate", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=5).read()
        except Exception:
            pass


def models(host: str) -> list[str] | None:
    """Models the Ollama server has, or None when it is not running."""
    try:
        with urllib.request.urlopen(host.rstrip("/") + "/api/tags", timeout=3) as r:
            return [m["name"] for m in json.loads(r.read())["models"]]
    except OSError:
        return None


def pick(model: str, have: list[str] | None) -> str:
    """The wanted model, or the other Qwen3 size when this server lacks it."""
    return model if not have or model in have else next((m for m in ("qwen3:8b", "qwen3:14b") if m in have), model)


class FakeLLM(LLM):
    """Deterministic stand-in for tests: returns queued responses or a handler result."""
    def __init__(self, handler=None, queue: list[str] | None = None):
        self.handler, self.queue, self.calls = handler, list(queue or []), []

    def chat(self, system, user, json_mode=False, temperature=0.4, most=0):
        self.calls.append((system[:60], user[:200]))
        if self.queue:
            return self.queue.pop(0)
        return self.handler(system, user) if self.handler else "{}"


class CachedLLM(LLM):
    """Replays identical prompts from disk -> re-runs/resumes are deterministic and free."""
    def __init__(self, inner: LLM, cache, salt: str = ""):
        self.inner, self.cache, self.salt = inner, cache, salt

    def chat(self, system, user, json_mode=False, temperature=0.4, most=0):
        from .kho import key
        k = key("llm", self.salt, system, user, json_mode, temperature)
        old = self.cache.text("llm", k)
        return old if old is not None else self.cache.put_text("llm", k, self.inner.chat(system, user, json_mode, temperature, most), user, may=self.salt)

    def unload(self):
        getattr(self.inner, "unload", lambda: None)()
