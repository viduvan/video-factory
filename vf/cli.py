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


if __name__ == "__main__":
    app()
