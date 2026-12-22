"""Motion-graphics videos from a scene script (motion.json) + style template – the engine behind /gen-video."""
from pathlib import Path
STYLES_DIR = Path(__file__).parent / "styles"


def list_styles() -> dict[str, str]:
    out = {}
    for md in sorted(STYLES_DIR.glob("*.md")):
        out[md.stem] = md.read_text(encoding="utf-8").split("---", 2)[-1].strip()
    return out
