"""vf – command line."""
from __future__ import annotations
from pathlib import Path
from typing import Optional
import json
import typer
from . import config
from .core.ffmpeg import require

app = typer.Typer(add_completion=False, help="Video Factory: docu shorts & audio-story videos from data.")


@app.command()
def run(project: Path = typer.Argument(..., help="path/to/project.yaml"),
        only: Optional[str] = typer.Option(None, help="comma list: prompts,tts,video (subset of stages)")):
    """Build a project end-to-end (cached: re-runs only what changed)."""
    require()
    proj = config.load(project)
    stages = set(only.split(",")) if only else None
    if proj.type == "story":
        from .story.pipeline import run as go
    elif proj.type == "motion":
        from .motion.pipeline import run_motion as go
    elif proj.type == "puppet":
        from .puppet.pipeline import run_puppet as go
    elif proj.type == "footage":
        from .footage.dung import run_footage as go
    else:
        from .docu.pipeline import run_docu as go
    res = go(proj, stages)
    if proj.type != "footage" and not stages:
        from .release import keep
        res["ban_xuat"] = [x["file"] for x in keep(proj, res)]
    typer.echo(json.dumps(res, ensure_ascii=False, indent=2))


@app.command()
def init(kind: str = typer.Argument(..., help="story | docu"), dest: Path = typer.Argument(...)):
    """Scaffold a new project folder from the bundled example."""
    from .scaffold import copy
    copy(f"{kind}_demo", dest)
    typer.echo(f"created {dest}")


@app.command()
def info():
    """List registered engines and presets."""
    from .core.tts import available
    from .story.presets import list_presets
    from .docu import clips
    typer.echo(f"TTS providers : {available()}")
    typer.echo(f"Clip providers: {sorted(clips._REG)}")
    typer.echo(f"Story presets : {list_presets()}")
    from .motion import list_styles
    typer.echo("Motion styles : " + ", ".join(list_styles()))


agents_app = typer.Typer(help="Multi-agent mode: orchestrator + specialised agents")
app.add_typer(agents_app, name="agents")


@agents_app.command("list")
def agents_list():
    """Show every agent and its single responsibility."""
    from .agents.base import all_agents
    from .agents import teams, reviewer  # noqa: F401
    for a in all_agents().values():
        typer.echo(f"{a.name:12s} {'[LLM] ' if a.uses_llm else '      '}{a.role}")


@agents_app.command("run")
def agents_run(project: Path, auto_approve: bool = typer.Option(False, help="skip human gates")):
    """Run the plan; stops at a human gate (then use `vf agents approve/reject` and run again – cached)."""
    require()
    from .agents.runner import build
    orc = build(project, auto_approve=auto_approve); res = orc.run()
    typer.echo(json.dumps(res, ensure_ascii=False, indent=2))
    if (e := orc.ctx.reports.get("edit")) and e.ok and not e.wait:
        from .release import keep
        proj = config.load(project)
        for x in keep(proj, e.artifacts):
            typer.echo(f"Đã lưu bản xuất {x['file']}")
    pend = config.load(project)
    p = pend.p(pend.out_dir) / "pending_approval.json"
    if any("waiting_human" in v for v in res.values()) and p.exists():
        typer.echo(f"\n⏸ Chờ duyệt – xem {p} rồi chạy: vf agents approve {project}  |  vf agents reject {project} --note '...'")


@agents_app.command("approve")
def agents_approve(project: Path, note: str = ""):
    from .agents.runner import decide
    typer.echo(f"approved: {decide(project, True, note)}")


@agents_app.command("reject")
def agents_reject(project: Path, note: str = typer.Option(..., help="what must be fixed")):
    from .agents.runner import decide
    typer.echo(f"rejected: {decide(project, False, note)}")


review_app = typer.Typer(help="Evidence packs for Claude Code / human review")
app.add_typer(review_app, name="review")


@review_app.command("pack")
def review_pack(project: Path, every: float = typer.Option(None, help="seconds between frames (story)"),
                asr: bool = typer.Option(True, help="transcribe main video with faster-whisper if installed")):
    """Write out/review/ (REVIEW.md, review.json, contact sheets, texts)."""
    require()
    from .review import pack
    rv = pack(project, every, asr)
    typer.echo(f"review pack: {rv}/REVIEW.md")


@review_app.command("status")
def review_status(project: Path):
    """Task states + pending approval in one JSON."""
    proj = config.load(project); out = proj.p(proj.out_dir)
    st = json.loads((out / "run_state.json").read_text(encoding="utf-8")) if (out / "run_state.json").exists() else {}
    pend = json.loads((out / "pending_approval.json").read_text(encoding="utf-8")) if (out / "pending_approval.json").exists() else None
    typer.echo(json.dumps({"tasks": st.get("tasks", {}), "pending": pend}, ensure_ascii=False, indent=2))


puppet_app = typer.Typer(help="Phim hoạt hình nhân vật 2D (skill phim-su-2d)")
app.add_typer(puppet_app, name="puppet")


@puppet_app.command("new")
def puppet_new(dest: Path):
    """Tạo dự án mới từ mẫu examples/puppet_demo."""
    from .scaffold import copy
    copy("puppet_demo", dest)
    typer.echo(f"đã tạo {dest} – sửa sources.md, script.txt, story.json rồi: vf puppet check {dest}/project.yaml")


@puppet_app.command("check")
def puppet_check(project: Path):
    """Đánh số câu, bảng cảnh và cảnh báo (chưa cần giọng đọc)."""
    from .puppet.pipeline import check
    r = check(config.load(project))
    typer.echo("\n".join(r["table"] + [f"CẢNH BÁO: {w}" for w in r["warnings"]]))


@puppet_app.command("stills")
def puppet_stills(project: Path, fracs: str = typer.Option("0.5", help="vị trí trong cảnh, ví dụ 0.3,0.9")):
    """Ảnh xem trước mọi cảnh, thời gian ước lượng (chưa cần giọng đọc)."""
    from .puppet.pipeline import stills
    typer.echo("\n".join(stills(config.load(project), [float(x) for x in fracs.split(",")])))


motion_app = typer.Typer(help="Motion-graphics videos (engine behind /gen-video)")
app.add_typer(motion_app, name="motion")


@motion_app.command("styles")
def motion_styles():
    """List style templates and when to use them."""
    from .motion import list_styles
    for k, v in list_styles().items():
        typer.echo(f"{k:15s} {v}")


@motion_app.command("worlds")
def motion_worlds():
    """List the 3D worlds and shots usable in a scene3d scene."""
    from .motion.world3d import WORLDS
    for k, w in WORLDS.items():
        typer.echo(f"{k}: {w['desc']}")
        for s, desc in w["shots"].items():
            typer.echo(f"  {s:14s} {desc}")


@motion_app.command("new")
def motion_new(dest: Path, style: str = "", title: str = "Video mới", template: str = "general"):
    """Scaffold a motion project. --template general|history|3d (history = bộ cảnh lịch sử, captions + sfx; 3d = có cảnh 3D)."""
    from .scaffold import motion
    style = motion(dest, template, style)
    typer.echo(f"created {dest} (template={template}, style={style}) – sửa motion.json rồi: vf motion stills {dest}/project.yaml")


@motion_app.command("stills")
def motion_stills(project: Path):
    """Fast preview: one still per scene, one per shot for 3D (near the end of its narration) → out/stills/*.jpg."""
    require()
    from .motion.pipeline import run_motion
    r = run_motion(config.load(project), {"stills"})
    typer.echo(json.dumps(r, ensure_ascii=False, indent=2))


footage_app = typer.Typer(help="Phim tư liệu: lời đọc + phim.json + giọng đã thu (dựng bằng vf run)")
app.add_typer(footage_app, name="footage")


@footage_app.command("nhap")
def footage_import(src: Path = typer.Argument(..., help="phim cũ có cong_cu/kich_hinh.py"), dest: Path = typer.Argument(..., help="thư mục mới")):
    """Nạp phim làm bằng script riêng sang phim.json; không ghi gì vào thư mục cũ."""
    from .footage.nhap import nhap
    for x in nhap(src, dest):
        typer.echo("- " + x)
    typer.echo(f"Đã nạp vào {dest}")


@footage_app.command("moc")
def footage_check(folder: Path = typer.Argument(...)):
    """Tính mốc và liệt kê chỗ cần sửa, không dựng hình."""
    from .footage.dung import plan
    from .voice.store import Store
    _, m, bad = plan(Store(folder))
    typer.echo(f"Dài {int(m['T'] // 60)}:{m['T'] % 60:04.1f}, {len(m['O'])} mục lời, {len(m['S'])} cảnh, {len(bad)} chỗ cần xem")
    for x in bad:
        typer.echo(f"- {x['id']}: {x['msg']}" if x["id"] else f"- {x['msg']}")


tts_app = typer.Typer(help="Voice helpers (AI Studio / inbox workflow)")
app.add_typer(tts_app, name="tts")


@tts_app.command("requests")
def tts_requests(project: Path):
    """List lines still waiting for externally made audio (AI Studio web / by hand)."""
    from .core.tts.providers.inbox import requests
    proj = config.load(project); d = proj.p("tts_inbox"); rows = requests(d)
    if not rows:
        typer.echo("không có yêu cầu nào"); return
    todo = [{k: v for k, v in r.items() if k != "file"} for r in rows if not r["file"]]
    typer.echo(json.dumps({"inbox": str(d), "total": len(rows), "todo": todo}, ensure_ascii=False, indent=2))


@tts_app.command("import")
def tts_import(project: Path, src: Path, prefix: str = typer.Option("", help="strip this prefix from file names")):
    """Copy audio files named <line_id>.<ext> (optionally with a prefix, e.g. 'QTKS_') from SRC into tts_inbox/."""
    from .core.tts.providers.inbox import receive
    proj = config.load(project); d = proj.p("tts_inbox"); d.mkdir(parents=True, exist_ok=True)
    man = d / "_requests.jsonl"
    want = {json.loads(l)["id"] for l in man.read_text(encoding="utf-8").splitlines() if l.strip()} if man.exists() else None
    n = 0
    for f in sorted(src.iterdir()):
        if f.suffix.lower() not in (".wav", ".mp3", ".m4a", ".ogg", ".flac"):
            continue
        lid = f.stem[len(prefix):] if prefix and f.stem.startswith(prefix) else f.stem
        if want is None or lid in want:
            receive(d, lid, f); n += 1
    typer.echo(f"imported {n} file(s) → {d}")


@app.command()
def ui(port: int = typer.Option(8787, help="cổng trên máy này"),
       projects: Path = typer.Option(Path(__file__).resolve().parent.parent / "projects", help="thư mục chứa các phim"),
       browser: bool = typer.Option(True, help="tự mở trình duyệt"),
       shortcut: bool = typer.Option(False, "--tao-bieu-tuong", help="chỉ tạo biểu tượng VF Studio trong danh sách ứng dụng và ngoài màn hình")):
    """Mở VF Studio: giao diện web chạy trên máy (chỉ máy này truy cập được)."""
    if shortcut:
        from .ui.shortcut import install
        typer.echo("Đã tạo:\n" + "\n".join(f"  {f}" for f in install())); return
    require()
    import os, signal, threading, webbrowser
    from .ui import find
    port, running = find.port(port, projects)
    url = f"http://127.0.0.1:{port}"
    if running:
        typer.echo(f"VF Studio đang mở sẵn: {url}")
        if browser:
            webbrowser.open(url)
        return
    import uvicorn
    from .ui.server import create_app
    if browser:
        threading.Thread(target=lambda: find.wait(port) and webbrowser.open(url), daemon=True).start()
    typer.echo(f"VF Studio: {url}\nGiữ cửa sổ này mở trong lúc làm. Tắt: Ctrl+C hoặc đóng cửa sổ.")
    if hasattr(signal, "SIGHUP"):                                          # đóng cửa sổ terminal cũng tắt gọn như Ctrl+C
        signal.signal(signal.SIGHUP, lambda *_: os.kill(os.getpid(), signal.SIGTERM))
    uvicorn.run(create_app(projects, port), host="127.0.0.1", port=port, log_level="warning")


if __name__ == "__main__":
    app()
