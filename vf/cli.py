"""vf – command line."""
from __future__ import annotations
from pathlib import Path
from typing import Optional
import json, shutil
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
    else:
        from .docu.pipeline import run_docu as go
    typer.echo(json.dumps(go(proj, stages), ensure_ascii=False, indent=2))


@app.command()
def init(kind: str = typer.Argument(..., help="story | docu"), dest: Path = typer.Argument(...)):
    """Scaffold a new project folder from the bundled example."""
    src = Path(__file__).resolve().parent.parent / "examples" / f"{kind}_demo"
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns("out", ".vfcache"))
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
    res = build(project, auto_approve=auto_approve).run()
    typer.echo(json.dumps(res, ensure_ascii=False, indent=2))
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


if __name__ == "__main__":
    app()
