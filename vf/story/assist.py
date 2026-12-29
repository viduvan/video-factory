"""Việc cần Qwen3 (đoán vai, gợi ý cảnh vẽ, tiêu đề/mô tả) và máy vẽ/máy tạo nhạc cho truyện."""
from __future__ import annotations
import atexit, contextlib, json, os, random, re, shutil, subprocess, time
from pathlib import Path
from ..core import gen
from ..core import kho
from ..core.llm import LLM, OllamaLLM, a_list, an_object, models, pick
from ..voice import files as F
from ..voice.store import Store
from . import studio

HOME_MODELS = Path.home() / ".ollama/models"
SHARED_MODELS = Path("/usr/share/ollama/.ollama/models")
SPEECH = re.compile(r'^\s*["“«\-–—]')
NARRATOR = {"narrator", "người dẫn", "người dẫn chuyện", "người kể", "người kể chuyện", ""}


def _store(model: str) -> Path | None:
    """Kho model của Ollama đang có model này; kho của bạn trước, kho chung sau."""
    name, _, tag = model.partition(":")
    return next((d for d in (HOME_MODELS, SHARED_MODELS) if (d / "manifests/registry.ollama.ai/library" / name / (tag or "latest")).exists()),
                SHARED_MODELS if SHARED_MODELS.is_dir() else None)


def _stop(llm: OllamaLLM | None, proc: subprocess.Popen | None) -> None:
    if llm:
        llm.unload()
    if proc and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(15)
        except subprocess.TimeoutExpired:
            proc.kill()


_kept: set[str] = set()              # model đã hẹn trả VRAM khi tiến trình kết thúc


@contextlib.contextmanager
def qwen(cfg, keep: bool = False):
    """Dùng Ollama đang chạy; chưa chạy thì tự bật. keep: giữ model cho việc sau, tới khi tiến trình này kết thúc."""
    host, proc = cfg.host.rstrip("/"), None
    names = models(host)
    if names is None:
        if not shutil.which("ollama"):
            raise RuntimeError("Máy chưa cài Ollama nên không dùng được Qwen3")
        env = {**os.environ, "OLLAMA_HOST": host.split("//")[-1], "OLLAMA_NOPRUNE": "1"}
        if box := _store(cfg.model):
            env.setdefault("OLLAMA_MODELS", str(box))
        proc = subprocess.Popen(["ollama", "serve"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(60):
            time.sleep(0.5)
            if (names := models(host)) is not None:
                break
    model = pick(cfg.model, names); llm = OllamaLLM(model, host, num_ctx=cfg.num_ctx)
    try:
        if names is None:
            raise RuntimeError("Không bật được Ollama")
        if model not in names:
            raise RuntimeError(f"Ollama chưa có model {cfg.model}. Chạy: ollama pull {cfg.model}")
        yield llm
    finally:
        if not (keep and names):
            _stop(llm if names else None, proc)
        elif proc or model not in _kept:
            _kept.add(model); atexit.register(_stop, llm, proc)


@contextlib.contextmanager
def dummy_llm():
    """Trả lời cố định để chạy thử giao diện không cần GPU (VF_VOICE_ENGINE=dummy)."""
    from ..core.llm import FakeLLM

    def reply(system, user):
        if "dấu ?" in system:
            return json.dumps({n: "Mẹ" for n in re.findall(r"^\? (\d+):", user, re.M)})
        if "Chapter" in user:
            return json.dumps({"items": [{"chapter": int(c), "prompt": f"river at dusk, chapter {c}"} for c in re.findall(r"^Chapter (\d+)", user, re.M)]})
        return json.dumps({"title": "Tiêu đề thử", "description": "Mô tả thử.", "tags": ["truyện audio"], "hashtags": ["truyenaudio"]})
    yield FakeLLM(handler=reply)


# ---------- vai ----------
ROLE_SYS = ("Bạn là đạo diễn kịch truyền thanh. Với mỗi dòng có đánh dấu ?, xác định nhân vật nào đang nói, dựa vào các dòng xung quanh. "
            "Dùng đúng một tên ngắn cho mỗi nhân vật trong cả truyện; ưu tiên tên trong danh sách đã biết. "
            "Nếu dòng có lời kể lẫn với lời thoại, hoặc không chắc ai nói, trả về \"người dẫn\". "
            'Chỉ trả về JSON, mỗi số thứ tự một tên: {"1":"...","2":"..."}.')


def guess_roles(store: Store, llm: LLM, say=lambda **k: None, batch: int = 30) -> dict[str, str]:
    """Chỉ hỏi những đoạn mở đầu bằng dấu ngoặc kép hoặc gạch ngang; còn lại chắc chắn là người dẫn."""
    lines = [x for x in store.lines() if not x.get("title")]
    known = [r for r in dict.fromkeys(x["role"] for x in lines) if r != "narrator"]
    ask = {x["id"] for x in lines if SPEECH.match(x["t"]) and not x["the"] and x.get("vai_nguon") != "nguoi"}
    groups = [g for g in (lines[i:i + batch] for i in range(0, len(lines), batch)) if any(x["id"] in ask for x in g)]
    done: dict[str, str] = {}
    for k, g in enumerate(groups):
        say(done=k, total=len(groups), msg="Qwen3 đang đọc truyện")
        num = {str(n): x["id"] for n, x in enumerate([x for x in g if x["id"] in ask], 1)}; of_id = {i: n for n, i in num.items()}
        body = "\n".join(f"? {of_id[x['id']]}: {x['t'][:400]}" if x["id"] in of_id else f"  [{x['role']}] {x['t'][:400]}" for x in g)
        res = llm.chat_json(ROLE_SYS, f"Nhân vật đã biết: {', '.join(known) or 'chưa có'}\n\n{body}", most=60 + 20 * len(num),
                            shape=an_object({n: {"type": "string"} for n in num}))
        for n, role in res.items() if isinstance(res, dict) else []:
            if n not in num or not isinstance(role, str):
                continue
            r = re.sub(r"[\[\]\n]", "", role).strip()
            if r.lower() in NARRATOR:
                r = "narrator"
            else:
                r = next((q for q in known if q.lower() == r.lower()), r)
                if len(r) > 30 or (r not in known and len(known) >= 15):
                    continue
                if r not in known:
                    known.append(r)
            done[num[n]] = r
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
        res = llm.chat_json(IllustratorAgent.SYS, EACH_ALONE + "\n\n".join(f"Chapter {c} – {names[c]}:\n{text[c]}" for c in g), most=100 + 250 * len(g),
                            shape=an_object({"items": a_list(an_object({"chapter": {"type": "integer"}, "prompt": {"type": "string"}}), len(g), len(g))}))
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
        rel = f"hinh/ch{c:03d}_{img.stem[:8]}.png"; F.copy(img, store.root / rel)      # tên theo nội dung: chương đổi chỗ không đè ảnh của nhau
        studio.save_picture(store, c, seed=seed, file=rel)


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
                        ("Chỉ nêu dữ kiện, tên riêng, con số có trong lời đọc. Không giật tít." if phim else "Chỉ nêu điều có trong truyện. Không gọi là chuyện có thật nếu truyện không nói vậy. Mô tả chỉ giới thiệu nhân vật và tình huống mở đầu rồi dừng ở một câu gợi tò mò; tuyệt đối không kể đoạn cuối, không nói mọi chuyện kết thúc ra sao. Không ghi giọng đọc là người thật."),
                        most=1200, shape=an_object({"title": {"type": "string"}, "description": {"type": "string"}, "tags": a_list({"type": "string"}, 18, 8), "hashtags": a_list({"type": "string"}, 6, 3)}))
    if not isinstance(res, dict) or not isinstance(res.get("title"), str):
        raise ValueError("Qwen3 trả lời không đúng mẫu, hãy thử lại")
    strs = lambda v: [x for x in v if isinstance(x, str)] if isinstance(v, list) else []
    d = {"title": res["title"], "description": str(res.get("description") or ""), "tags": [t for t in strs(res.get("tags")) if not FALSE_TAG.search(t)], "hashtags": strs(res.get("hashtags"))}
    studio.save_publish(store, d)
    return d
