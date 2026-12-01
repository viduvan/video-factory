from pathlib import Path
import yaml

DIR = Path(__file__).parent


def load_preset(name: str) -> dict:
    p = DIR / f"{name}.yaml"
    if not p.exists():
        raise FileNotFoundError(f"preset '{name}' not found. Available: {list_presets()}")
    return yaml.safe_load(p.read_text(encoding="utf-8")) or {}


def list_presets() -> list[str]:
    return sorted(p.stem for p in DIR.glob("*.yaml"))
