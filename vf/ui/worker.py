"""Tiến trình GPU: nhận việc JSON từng dòng ở stdin, báo tiến độ JSON từng dòng ở stdout, giữ model giữa các việc.

Dừng việc = máy chủ kết thúc tiến trình này. Mọi file được ghi kiểu tạm-rồi-đổi-tên nên lượt cũ không hỏng.
"""
from __future__ import annotations
import json, os, queue, signal, sys, threading, traceback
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
            if job["kind"] in ("thu", "nghe_thu"):
                if engine is None:
                    say(ev="msg", msg="Đang nạp model giọng…")
                    from ..voice import engine as E
                    engine = E.load()
                say(ev="ready")
                (_record(projects, job, engine, say) if job["kind"] == "thu" else _sample(projects, job, engine))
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
        return {"msg": f"Đã tạo {dst.name}" + (f". {len(note)} điều cần biết: " + "; ".join(note[:6]) if note else ""), "res": {"slug": dst.name}}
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
    with assist.dummy_llm() if fake else assist.qwen(s.proj.llm) as llm:
        if kind == "vai":
            got = assist.guess_roles(s, llm, step); n = sum(r != "narrator" for r in got.values())
            return {"msg": f"{n} câu được gán cho nhân vật. Hãy xem lại vai trước khi thu"}
        step(done=0, total=1, msg="Qwen3 đang soạn")
        assist.write_publish(s, llm)
    return {"msg": "Đã soạn tiêu đề, mô tả, thẻ. Hãy đọc lại trước khi dùng"}


def _record(projects: Path, job: dict, engine, say) -> None:
    from ..voice.library import Library
    from ..voice.record import record_line, voice_ref
    from ..voice.store import Locked, Store
    store, lib = Store(projects / job["project"]), Library(projects)
    for i in job["ids"]:
        line = next((x for x in store.lines() if x["id"] == i), None)    # đọc lại mỗi câu: lời có thể vừa được sửa
        if line is None or line.get("goc"):
            say(ev="line", id=i, skip=True); continue
        try:
            ref = voice_ref(store, line)
            r = record_line(store, line, engine, lib.resolve(ref), ref=ref)
            say(ev="line", **r)
        except Locked:
            raise
        except Exception as e:                                           # một câu lỗi không làm dừng cả truyện
            traceback.print_exc()
            say(ev="line", id=i, error=str(e)[:200])


def _sample(projects: Path, job: dict, engine) -> None:
    from ..voice.library import Library
    from ..voice.reading import to_spoken
    out = projects / job["out"]; out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(".tam_" + out.name)
    engine.read(to_spoken(job["text"]), Library(projects).resolve(job["voice"]), tmp)
    os.replace(tmp, out)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
