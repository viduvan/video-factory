"""Việc cần Qwen3 (đoán vai, gợi ý cảnh vẽ, tiêu đề/mô tả) và máy vẽ/máy tạo nhạc cho truyện."""
from __future__ import annotations
import contextlib, json, os, random, re, shutil, subprocess, time, urllib.request
from pathlib import Path
from ..core import gen
from ..core import kho
from ..core.llm import LLM, OllamaLLM
from ..voice import files as F
from ..voice.store import Store
from . import studio

SHARED_MODELS = Path("/usr/share/ollama/.ollama/models")
SPEECH = re.compile(r'^\s*["“«\-–—]')
NARRATOR = {"narrator", "người dẫn", "người dẫn chuyện", "người kể", "người kể chuyện", ""}


def _models(host: str) -> list[str] | None:
    try:
        with urllib.request.urlopen(host + "/api/tags", timeout=3) as r:
            return [m["name"] for m in json.loads(r.read())["models"]]
    except OSError:
        return None


@contextlib.contextmanager
def qwen(cfg):
    """Dùng Ollama đang chạy; chưa chạy thì tự bật rồi tắt khi xong để trả VRAM."""
    host, proc = cfg.host.rstrip("/"), None
    names = _models(host)
    if names is None:
        if not shutil.which("ollama"):
            raise RuntimeError("Máy chưa cài Ollama nên không dùng được Qwen3")
        env = {**os.environ, "OLLAMA_HOST": host.split("//")[-1], "OLLAMA_NOPRUNE": "1"}
        if SHARED_MODELS.is_dir():
            env.setdefault("OLLAMA_MODELS", str(SHARED_MODELS))
        proc = subprocess.Popen(["ollama", "serve"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            time.sleep(0.5)
            if (names := _models(host)) is not None:
                break
    llm = OllamaLLM(cfg.model, host, keep_alive="5m", num_ctx=cfg.num_ctx)
    try:
        if names is None:
            raise RuntimeError("Không bật được Ollama")
        if cfg.model not in names:
            raise RuntimeError(f"Ollama chưa có model {cfg.model}. Chạy: ollama pull {cfg.model}")
        yield llm
    finally:
        if names:
            llm.unload()
        if proc:
            proc.terminate()
            try:
                proc.wait(15)
            except subprocess.TimeoutExpired:
                proc.kill()


@contextlib.contextmanager
def dummy_llm():
    """Trả lời cố định để chạy thử giao diện không cần GPU (VF_VOICE_ENGINE=dummy)."""
    from ..core.llm import FakeLLM

    def reply(system, user):
        if "dấu ?" in system:
            return json.dumps({"items": [{"id": i, "role": "Mẹ"} for i in re.findall(r"^\? (\S+):", user, re.M)]})
        if "Chapter" in user:
            return json.dumps({"items": [{"chapter": int(c), "prompt": f"river at dusk, chapter {c}"} for c in re.findall(r"^Chapter (\d+)", user, re.M)]})
        return json.dumps({"title": "Tiêu đề thử", "description": "Mô tả thử.", "tags": ["truyện audio"], "hashtags": ["truyenaudio"]})
    yield FakeLLM(handler=reply)


# ---------- vai ----------
ROLE_SYS = ("Bạn là đạo diễn kịch truyền thanh. Với mỗi dòng có đánh dấu ?, xác định nhân vật nào đang nói, dựa vào các dòng xung quanh. "
            "Dùng đúng một tên ngắn cho mỗi nhân vật trong cả truyện; ưu tiên tên trong danh sách đã biết. "
            "Nếu dòng có lời kể lẫn với lời thoại, hoặc không chắc ai nói, trả về \"người dẫn\". "
            'Chỉ trả về JSON {"items":[{"id":"...","role":"..."}]}.')


def guess_roles(store: Store, llm: LLM, say=lambda **k: None, batch: int = 30) -> dict[str, str]:
    """Chỉ hỏi những đoạn mở đầu bằng dấu ngoặc kép hoặc gạch ngang; còn lại chắc chắn là người dẫn."""
    lines = [x for x in store.lines() if not x.get("title")]
    known = [r for r in dict.fromkeys(x["role"] for x in lines) if r != "narrator"]
    ask = {x["id"] for x in lines if SPEECH.match(x["t"]) and not x["the"] and x.get("vai_nguon") != "nguoi"}
    groups = [g for g in (lines[i:i + batch] for i in range(0, len(lines), batch)) if any(x["id"] in ask for x in g)]
    done: dict[str, str] = {}
    for k, g in enumerate(groups):
        say(done=k, total=len(groups), msg="Qwen3 đang đọc truyện")
        body = "\n".join(f"{'?' if x['id'] in ask else ' '} {x['id']}: [{x['role']}] {x['t'][:400]}" for x in g)
        res = llm.chat_json(ROLE_SYS, f"Nhân vật đã biết: {', '.join(known) or 'chưa có'}\n\n{body}")
        items = res.get("items") if isinstance(res, dict) else None
        for it in items if isinstance(items, list) else []:
            if not isinstance(it, dict) or it.get("id") not in ask or not isinstance(it.get("role"), str):
                continue
            r = re.sub(r"[\[\]\n]", "", it["role"]).strip()
            if r.lower() in NARRATOR:
                r = "narrator"
            else:
                r = next((q for q in known if q.lower() == r.lower()), r)
                if len(r) > 30 or (r not in known and len(known) >= 15):
                    continue
                if r not in known:
                    known.append(r)
            done[it["id"]] = r
    store.set_roles(done, by_user=False)
    return done


# ---------- ảnh ----------
# Máy vẽ không nhớ ảnh trước: thiếu nơi chốn ở một chương thì chương đó ra cảnh và người nước khác.
EACH_ALONE = ("Each picture is drawn alone by a model that has not read the story. In EVERY prompt state the country (Vietnamese village, Vietnamese people, unless the text says "
              "otherwise), the period, the weather, and each character's age, hair and clothes, worded the same way in every chapter.\n\n")
FALSE_TAG = re.compile(r"có thật|chuyện thật|người thật|true story|real story", re.I)       # Qwen3 hay tự thêm, truyện không hề nói vậy


def suggest_prompts(store: Store, llm: LLM, chs: list[int], say=lambda **k: None, batch: int = 6) -> None:
    from ..agents.story_agents import IllustratorAgent
    text: dict[int, str] = {}
    for x in store.lines():
        if len(text.get(x["ch"], "")) < 1200:
            text[x["ch"]] = (text.get(x["ch"], "") + " " + x["t"]).strip()
    names = store.chapters(store.lines())
    for i in range(0, len(chs), batch):
        g = chs[i:i + batch]
        say(done=i, total=len(chs), msg="Qwen3 đang nghĩ cảnh vẽ")
        res = llm.chat_json(IllustratorAgent.SYS, EACH_ALONE + "\n\n".join(f"Chapter {c} – {names[c]}:\n{text[c]}" for c in g))
        got = {}
        for it in (res.get("items") if isinstance(res, dict) else None) or []:
            with contextlib.suppress(TypeError, ValueError, KeyError):
                got[int(it["chapter"])] = str(it["prompt"]).strip()[:600]
        for c in g:
            studio.save_picture(store, c, prompt=got.get(c) or f"A quiet Vietnamese landscape for a story chapter titled {names[c]}")


def draw(store: Store, chs: list[int], engine: str, redo: bool, say=lambda **k: None) -> None:
    cache = kho.of(store.root)
    for k, c in enumerate(chs):
        say(done=k, total=len(chs), msg="Đang vẽ ảnh")
        d = studio.pictures(store); p = d["ch"][str(c)]
        seed = random.randrange(1, 10 ** 6) if redo else p["seed"]
        img = gen.image_cached(f"{p['prompt']}, {d['style']}", cache, engine, 1344, 768, seed=seed)
        F.copy(img, store.root / f"hinh/ch{c:03d}_{seed}.png")
        studio.save_picture(store, c, seed=seed, file=f"hinh/ch{c:03d}_{seed}.png")


# ---------- nhạc ----------
def compose(store: Store, mood: str, extra: str, count: int, engine: str, say=lambda **k: None) -> list[str]:
    prompt = ", ".join(x for x in (gen.MOOD_PROMPTS.get(mood, mood), extra.strip()) if x)
    out = []
    for k in range(count):
        say(done=k, total=count, msg="Đang tạo nhạc")
        seed = random.randrange(1, 10 ** 6); rel = f"nhac/tao_{mood if mood in gen.MOOD_PROMPTS else 'rieng'}_{seed}.wav"
        tmp = store.root / "nhac" / f".tam_{seed}.wav"; tmp.parent.mkdir(exist_ok=True)
        try:
            gen.gen_music(prompt, 12 if engine == "dummy" else 118, tmp, engine, seed)
            F.copy(tmp, store.root / rel); kho.of(store.root).note("music", store.root / rel, prompt, may=engine, seed=seed)
        finally:
            tmp.unlink(missing_ok=True)
        out.append(rel)
        if store.kind != "truyen":                               # phim tư liệu: người dùng tự đặt nhạc vào chương
            continue
        cur = studio.settings(store)["nhac"]["files"]
        studio.save_settings(store, {"nhac": {"files": cur + [rel]}})
    return out


# ---------- đăng ----------
def write_publish(store: Store, llm: LLM) -> dict:
    from ..agents.story_agents import PublisherAgent
    text, phim = "\n".join(x["t"] for x in store.lines() if x["t"]), store.kind == "tulieu"
    if len(text) > 9000:                                   # đầu, giữa, cuối: để mô tả đúng cả kết truyện
        m = len(text) // 2; text = f"{text[:4000]}\n…\n{text[m - 1000:m + 1000]}\n…\n{text[-3000:]}"
    res = llm.chat_json(PublisherAgent.SYS, f"{'Tên phim tư liệu' if phim else 'Tên truyện'}: {store.title}\nCác chương: {list(store.chapters(store.lines()).values())[:60]}\n{'Lời đọc' if phim else 'Truyện'}:\n{text}\n\n" +
                        ("Chỉ nêu dữ kiện, tên riêng, con số có trong lời đọc. Không giật tít." if phim else "Chỉ nêu điều có trong truyện. Không gọi là chuyện có thật nếu truyện không nói vậy. Không tiết lộ kết truyện. Không ghi giọng đọc là người thật."))
    if not isinstance(res, dict) or not isinstance(res.get("title"), str):
        raise ValueError("Qwen3 trả lời không đúng mẫu, hãy thử lại")
    strs = lambda v: [x for x in v if isinstance(x, str)] if isinstance(v, list) else []
    d = {"title": res["title"], "description": str(res.get("description") or ""), "tags": [t for t in strs(res.get("tags")) if not FALSE_TAG.search(t)], "hashtags": strs(res.get("hashtags"))}
    studio.save_publish(store, d)
    return d
