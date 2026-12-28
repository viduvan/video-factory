"""Local LLM client (Ollama HTTP API, no extra deps). Default model: qwen3:14b."""
from __future__ import annotations
import json, os, re, urllib.request
from abc import ABC, abstractmethod


class TooLong(ValueError):
    """The model kept writing until it ran out of room: usually it is repeating itself."""


class LLM(ABC):
    @abstractmethod
    def chat(self, system: str, user: str, json_mode: bool = False, temperature: float = 0.4) -> str: ...

    def chat_json(self, system: str, user: str, temperature: float = 0.2, retries: int = 2):
        last = ""
        for _ in range(retries + 1):
            try:
                last = self.chat(system, user, json_mode=True, temperature=temperature)
                return json.loads(_strip(last))
            except (json.JSONDecodeError, TooLong) as e:
                last = last or str(e)
                user = user + "\n\nChỉ trả về JSON hợp lệ, không giải thích."
        raise ValueError(f"LLM did not return valid JSON: {last[:300]}")


def _strip(s: str) -> str:
    s = re.sub(r"<think>.*?</think>", "", s, flags=re.S).strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", s, re.S)
    return m.group(1) if m else s


class OllamaLLM(LLM):
    def __init__(self, model: str | None = None, host: str | None = None, keep_alive: str | int = 0,
                 num_ctx: int = 8192, think: bool = False):
        self.model = model or os.environ.get("VF_LLM_MODEL", "qwen3:14b")
        self.host = (host or os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")).rstrip("/")
        self.keep_alive, self.num_ctx, self.think = keep_alive, num_ctx, think

    def chat(self, system, user, json_mode=False, temperature=0.4):
        room = max(1024, self.num_ctx - len(system + user) // 4)      # without a limit a repeating model writes until the HTTP timeout
        body = {"model": self.model, "stream": False, "keep_alive": self.keep_alive, "think": self.think,
                "options": {"temperature": temperature, "num_ctx": self.num_ctx, "num_predict": room},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        if json_mode:
            body["format"] = "json"
        req = urllib.request.Request(f"{self.host}/api/chat", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as r:
            res = json.loads(r.read())
        if res.get("done_reason") == "length":
            raise TooLong(f"LLM viết quá {room} token mà chưa xong")
        return _strip(res["message"]["content"])

    def unload(self):
        """Free VRAM before a GPU-heavy agent (TTS/FLUX/Wan) runs."""
        body = {"model": self.model, "keep_alive": 0, "prompt": ""}
        req = urllib.request.Request(f"{self.host}/api/generate", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"})
        try:
            urllib.request.urlopen(req, timeout=30).read()
        except Exception:
            pass


class FakeLLM(LLM):
    """Deterministic stand-in for tests: returns queued responses or a handler result."""
    def __init__(self, handler=None, queue: list[str] | None = None):
        self.handler, self.queue, self.calls = handler, list(queue or []), []

    def chat(self, system, user, json_mode=False, temperature=0.4):
        self.calls.append((system[:60], user[:200]))
        if self.queue:
            return self.queue.pop(0)
        return self.handler(system, user) if self.handler else "{}"


class CachedLLM(LLM):
    """Replays identical prompts from disk -> re-runs/resumes are deterministic and free."""
    def __init__(self, inner: LLM, cache, salt: str = ""):
        self.inner, self.cache, self.salt = inner, cache, salt

    def chat(self, system, user, json_mode=False, temperature=0.4):
        from .kho import key
        k = key("llm", self.salt, system, user, json_mode, temperature)
        old = self.cache.text("llm", k)
        return old if old is not None else self.cache.put_text("llm", k, self.inner.chat(system, user, json_mode, temperature), user, may=self.salt)

    def unload(self):
        getattr(self.inner, "unload", lambda: None)()
