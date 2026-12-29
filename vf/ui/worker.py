"""Tiến trình GPU: nhận việc JSON từng dòng ở stdin, báo tiến độ JSON từng dòng ở stdout, giữ model giữa các việc.

Dừng việc = máy chủ kết thúc tiến trình này. Mọi file được ghi kiểu tạm-rồi-đổi-tên nên lượt cũ không hỏng.
"""
from __future__ import annotations
import collections, json, os, queue, re, signal, subprocess, sys, threading, traceback
from pathlib import Path


def main(projects: Path) -> None:
    out = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1)      # các thư viện in ra stdout → chuyển sang nhật ký
    os.dup2(2, 1)
    say = lambda **kw: out.write(json.dumps(kw, ensure_ascii=False) + "\n")

    def stop(*_):
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, signal.SIG_IGN)                         # Ctrl+C ở terminal: máy chủ sẽ dừng tiến trình này
    jobs: queue.Queue = queue.Queue()

    def listen():
        for line in sys.stdin:
            jobs.put(json.loads(line))
        if os.getpgrp() == os.getpid():                                  # máy chủ đã tắt: dừng cả ffmpeg, Ollama đang chạy
            os.killpg(0, signal.SIGTERM)
        else:
            os.kill(os.getpid(), signal.SIGTERM)
    threading.Thread(target=listen, daemon=True).start()

    engine = None
    while True:
        job = jobs.get()
        try:
            res = None
            if job["kind"] in ("thu", "nghe_thu", "nhanh"):
                if job["kind"] == "nhanh":
                    say(ev="step", done=0, total=len(job["ids"]) + 5, msg="")
                if engine is None and (job["kind"] != "nhanh" or job["ids"]):
                    say(ev="msg", msg="Đang nạp model giọng…")
                    from ..voice import engine as E
                    engine = E.load()
                say(ev="ready")
                res = {"thu": _record, "nhanh": _quick, "nghe_thu": _sample}[job["kind"]](projects, job, engine, say)
            else:
                res = _story(projects, job, lambda **k: say(ev="step", **k))
            say(ev="end", ok=True, **(res or {}))
        except Exception as e:
            traceback.print_exc()
            say(ev="end", ok=False, msg=(str(e) if isinstance(e, (ValueError, RuntimeError)) else f"{type(e).__name__}: {e}")[:300])


def _story(projects: Path, job: dict, step) -> dict:
    """Việc của truyện audio; trả về {"msg", "res"} cho hàng đợi."""
    from ..core import gen
    from ..story import assist, studio
    from ..voice.store import Store
    if job["kind"] == "nhap":
        from ..footage.nhap import nhap
        dst = projects / Path(job["dich"]).name; step(done=0, total=1, msg="Đang chép giọng, nhạc và cảnh"); note = nhap(projects / job["project"], dst)
        return {"msg": f"Đã tạo {dst.name}" + (f". {len(note)} điều cần biết: " + "; ".join(note) if note else ""), "res": {"slug": dst.name}}
    if job["kind"] == "vf":
        return _vf(projects / job["project"], job["viec"], step)
    s, fake, kind = Store(projects / job["project"]), os.environ.get("VF_VOICE_ENGINE") == "dummy", job["kind"]
    s._writable()
    if kind == "tai":
        from ..footage.tai import download
        return {"msg": "Đã tải xong. Hãy xem lại dòng nguồn", "res": {"nguon": download(s, job["link"], projects, step)}}
    if kind in ("xuat", "xem_thu") and s.kind == "tulieu":
        from ..footage.dung import export
        v = export(s, job.get("chs"), job.get("name", ""), "thu" if kind == "xem_thu" else "video", step); n = len(v["bad"])
        return {"msg": f"Đã xuất {v['file']}" + (f", {n} chỗ cần xem lại" if n else ""), "res": {"n": v.get("n")}}
    if kind in ("xuat", "xem_thu"):
        v = studio.export(s, job.get("chs"), job.get("name", ""), "thu" if kind == "xem_thu" else job["loai"], step)
        return {"msg": f"Đã xuất {v['file']}", "res": {"n": v.get("n")}}
    if kind == "nhac":
        engine = "dummy" if fake else s.proj.music.generator if s.proj.music.generator in ("stableaudio", "acestep") else "stableaudio"
        return {"msg": "", "res": {"files": assist.compose(s, job["mood"], job["extra"], job["count"], engine, step)}}
    if kind == "anh":
        need = [c for c in job["chs"] if not studio.pictures(s)["ch"].get(str(c), {}).get("prompt")]
        if need:
            step(done=0, total=len(need), msg="Đang nạp Qwen3")
            gen._klein_release()
            with assist.dummy_llm() if fake else assist.qwen(s.proj.llm) as llm:
                assist.suggest_prompts(s, llm, need, step)
        engine = "dummy" if fake else s.proj.story.image_engine if s.proj.story.image_engine in ("flux", "flux2klein") else "flux2klein"
        assist.draw(s, job["chs"], engine, job["redo"], step)
        return {}
    step(done=0, total=1, msg="Đang nạp Qwen3")
    with assist.dummy_llm() if fake else assist.qwen(s.proj.llm, keep=True) as llm:
        if kind == "vai":
            got = assist.guess_roles(s, llm, step); n = sum(r != "narrator" for r in got.values())
            return {"msg": f"{n} câu được gán cho nhân vật. Hãy xem lại vai trước khi thu"}
        step(done=0, total=1, msg="Qwen3 đang soạn")
        assist.write_publish(s, llm)
    return {"msg": "Đã soạn tiêu đề, mô tả, thẻ. Hãy đọc lại trước khi dùng"}


CMD = {("motion", "anh_mau"): [["motion", "stills"]], ("puppet", "anh_mau"): [["puppet", "check"], ["puppet", "stills"]], ("docu", "doi"): [["agents", "run"]]}
SAY = [(r"\[(\d+)/(\d+)\] cảnh", "Vẽ cảnh"), (r"chunk (\d+)/(\d+)", "Vẽ hình"), (r"TTS done", "Đã có giọng đọc"), (r"music: ", "Đã có nhạc"), (r"▶ (\w+)", "Đội agent: "), (r"✘ (\w+) chưa đạt", "Làm lại bước "), (r"3D on", "Mở cảnh 3D")]


def _vf(root: Path, viec: str, step) -> dict:
    from ..config import load
    from ..story.assist import qwen
    if viec == "doi" and (llm := load(root / "project.yaml").llm).provider == "ollama":
        step(done=0, total=1, msg="Đang bật Qwen3")
        with qwen(llm):                                                 # tự bật Ollama nếu chưa chạy, xong thì tắt
            return _command(root, viec, step)
    return _command(root, viec, step)


def _command(root: Path, viec: str, step) -> dict:
    """Chạy lệnh vf trong tiến trình riêng: VRAM được trả ngay khi xong, và luôn giống hệt chạy trong terminal."""
    from .. import release
    from ..panel import Panel
    p = Panel(root)
    if viec in ("dung", "doi") and not release.versions(root) and (f := p.film()):
        step(done=0, total=1, msg="Giữ lại phim đã dựng trước đây"); release.keep(p.proj, {"video": str(f)})
    old = {v["n"] for v in release.versions(root)}; T = {t["id"]: t["ten"] for t in p.steps()}
    step(done=0, total=1, msg="Đang bắt đầu")
    for cmd in CMD.get((p.kind, viec), [["review", "pack"] if viec == "review" else ["run"]]):
        r = subprocess.Popen([sys.executable, "-m", "vf.cli", *cmd, str(p.yaml)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", bufsize=1,
                             cwd=Path(__file__).resolve().parents[2], env={**os.environ, "_TYPER_STANDARD_TRACEBACK": "1", "PYTHONUNBUFFERED": "1", "TERM": "dumb"})
        tail: collections.deque = collections.deque(maxlen=60)
        for line in r.stdout:
            print(line, end="", file=sys.stderr); tail.append(line.rstrip())
            for rx, msg in SAY:
                if m := re.search(rx, line):
                    g = m.groups()
                    if len(g) == 2:
                        step(done=int(g[0]), total=int(g[1]), msg=f"{msg} {g[0]}/{g[1]}")
                    else:
                        step(done=0, total=1, msg=msg + (T.get(g[0], g[0]) if g else ""))
                    break
        if r.wait():
            if any("InboxPending" in x for x in tail):
                n = sum(not x["file"] for x in p._requests()); return {"msg": f"Cần {n} câu giọng từ AI Studio. Xem mục Giọng AI Studio", "res": {"can": "giong"}}
            i = next((i for i in range(len(tail) - 1, -1, -1) if re.match(r"[\w.]*(Error|Exception|Limited|Exit)\b", tail[i])), len(tail) - 1)
            raise RuntimeError(re.sub(r"^[\w.]*?(\w+): ", lambda m: "" if m[1] in ("ValueError", "RuntimeError", "FileNotFoundError", "FFmpegError") else m[1] + ": ", " ".join(list(tail)[i:][:4])) if tail else "Lệnh vf dừng đột ngột")
    if viec == "anh_mau":
        bad = (json.loads(f.read_text(encoding="utf-8")) if (f := p.out / "kiem_tra.json").exists() else {}).get("warnings", [])
        return {"msg": f"Đã có ảnh mẫu, {len(bad)} cảnh báo" if bad else "Đã có ảnh mẫu"}
    if viec == "review":
        return {"msg": "Đã đo xong. Hãy xem mục Kiểm tra"}
    new = [v["n"] for v in release.versions(root) if v["n"] not in old]; luu = f"Đã lưu bản v{max(new)}. " if new else ""
    if viec == "doi":
        S = p.steps(); hong = next((s for s in S if s["tt"] == "failed"), None)
        if hong:
            raise RuntimeError(f"{hong['ten']}: chưa đạt sau {hong['lan']} lần. " + " ".join(hong["sua"]))
        if w := p.pending():
            return {"msg": f"{luu}Chờ bạn duyệt: {w['ten']}", "res": {"can": "duyet"}}
        wait = next((s for s in S if s["tt"] == "waiting_human"), None)
        return {"msg": luu + (f"{wait['ten']}: {wait['ghi']}" if wait else "Đội agent đã xong mọi bước")}
    return {"msg": luu or "Đã dựng xong, phim không đổi so với bản trước"}


def _record(projects: Path, job: dict, engine, say) -> None:
    from ..voice.engine import BATCH
    from ..voice.library import Library
    from ..voice.record import record_batch, record_line, voice_ref
    from ..voice.store import Locked, Store
    store, lib = Store(projects / job["project"]), Library(projects)
    todo, size = list(job["ids"]), BATCH if store.kind == "truyen" else 1     # phim tư liệu: ít câu, chọn kỹ từng câu
    while todo:
        now = {x["id"]: x for x in store.lines()}                        # đọc lại mỗi lô: lời có thể vừa được sửa
        for i in [i for i in todo[:size] if i not in now or now[i].get("goc")]:
            say(ev="line", id=i, skip=True); todo.remove(i)
        if not todo or todo[0] not in now:
            continue
        ref = store.voice_for(now[todo[0]]["role"])                      # mỗi lô một giọng, lấy theo thứ tự truyện
        lot = [now[i] for i in todo if i in now and not now[i].get("goc") and store.voice_for(now[i]["role"]) == ref][:size]
        left = {x["id"] for x in lot}; todo = [i for i in todo if i not in left]
        try:
            if size > 1:
                voice_ref(store, lot[0])
                for r in record_batch(store, lot, engine, lib.resolve(ref), ref=ref):
                    left.discard(r["id"]); say(ev="line", **r)
        except Locked:
            raise
        except Exception:                                                # cả lô hỏng (hết VRAM…): làm lại từng câu
            traceback.print_exc()
        for x in [x for x in lot if x["id"] in left]:
            try:
                say(ev="line", **record_line(store, x, engine, lib.resolve(voice_ref(store, x)), ref=ref))
            except Locked:
                raise
            except Exception as e:                                       # một câu lỗi không làm dừng cả truyện
                traceback.print_exc()
                say(ev="line", id=x["id"], error=str(e)[:200])


def _quick(projects: Path, job: dict, engine, say) -> dict:
    """Làm nhanh (các chương đã chọn hoặc cả truyện): thu câu còn thiếu rồi xuất luôn, không chờ AI vẽ. Còn câu chưa chắc thì dừng để người dùng nghe."""
    from ..story import studio
    from ..voice.store import Store
    if job["ids"]:
        _record(projects, job, engine, say)
    s, chs = Store(projects / job["project"]), job.get("chs"); n = len(job["ids"])
    if k := len(studio.todo(s, chs)):
        raise ValueError(f"Còn {k} câu chưa thu được. Xem các câu lỗi, sửa lời rồi bấm “Làm nhanh” lần nữa")
    if k := len(studio.doubtful(s, chs)):
        raise ValueError(f"Đã thu xong, còn {k} câu khớp thấp. Mở mục “Khớp thấp”, nghe rồi đánh dấu đã nghe hoặc thu lại, sau đó bấm “Làm nhanh” lần nữa")
    v = studio.export(s, chs, job.get("name", ""), job["loai"], lambda done, total, msg: say(ev="step", done=n + done, total=n + total, msg=msg),
                      nen=studio.quick_background(s))
    return {"msg": f"Đã xuất {v['file']}", "res": {"n": v.get("n")}}


def _sample(projects: Path, job: dict, engine, say) -> None:
    from ..voice.library import Library
    from ..voice.reading import to_spoken
    out = projects / job["out"]; out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(".tam_" + out.name)
    engine.read(to_spoken(job["text"]), Library(projects).resolve(job["voice"]), tmp)
    os.replace(tmp, out)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
