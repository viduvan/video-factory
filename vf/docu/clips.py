"""Clip providers: where scene footage comes from. Engine (Veo API / Flow export) is pluggable."""
from __future__ import annotations
from abc import ABC, abstractmethod
from pathlib import Path
from .schema import Scene, Script

_REG: dict[str, type["ClipProvider"]] = {}


def register(c):
    _REG[c.name] = c
    return c


class ClipProvider(ABC):
    name = "base"

    @abstractmethod
    def get(self, script: Script, sc: Scene, clips_dir: Path) -> Path: ...


@register
class FileClips(ClipProvider):
    """Clips already exist on disk (e.g. exported from Google Flow)."""
    name = "file"

    def get(self, script, sc, clips_dir):
        p = Path(sc.clip) if sc.clip else clips_dir / f"{sc.id}.mp4"
        if not p.is_absolute():
            p = clips_dir / p if not sc.clip else clips_dir.parent / p
        if not p.exists():
            raise FileNotFoundError(f"[{sc.id}] missing clip {p}. Prompt:\n{script.prompt_for(sc)}")
        return p


@register
class VeoClips(ClipProvider):
    """Placeholder adapter – fill in once the Veo access method (Gemini API / Vertex) is decided."""
    name = "veo"

    def get(self, script, sc, clips_dir):
        out = clips_dir / f"{sc.id}.mp4"
        if out.exists():
            return out
        raise NotImplementedError("Veo engine not chosen yet – generate manually and use clip_provider: file. "
                                  f"Prompt for {sc.id}:\n{script.prompt_for(sc)}")


def get_provider(name: str) -> ClipProvider:
    return _REG[name]()


def export_prompts(script: Script, out: Path) -> Path:
    """Write every scene's full Veo prompt to a text file (works with manual Flow today)."""
    with open(out, "w", encoding="utf-8") as f:
        for sc in script.scenes:
            f.write(f"### {sc.id}\n{script.prompt_for(sc)}\n\n")
    return out
