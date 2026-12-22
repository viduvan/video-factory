import shutil, subprocess
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parent.parent


def make_clip(path: Path, color: str, dur: float = 4, tone: int = 300):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={color}:s=640x360:r=24:d={dur}",
                    "-f", "lavfi", "-i", f"sine=f={tone}:d={dur}", "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(path)], check=True)


@pytest.fixture
def story_proj(tmp_path):
    d = tmp_path / "story"
    shutil.copytree(ROOT / "examples" / "story_demo", d)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=f=220:d=20", "-af", "volume=0.2",
                    str(d / "assets" / "music" / "bed.wav")], check=True)
    return d / "project.yaml"


@pytest.fixture
def docu_proj(tmp_path):
    d = tmp_path / "docu"
    shutil.copytree(ROOT / "examples" / "docu_demo", d)
    for sid, col in [("S01", "orange"), ("S02", "brown"), ("S03", "navy")]:
        make_clip(d / "clips" / f"{sid}.mp4", col)
    return d / "project.yaml"


@pytest.fixture(autouse=True)
def no_whisper(monkeypatch):
    """The dummy voice is a tone, so real speech recognition would rightly reject it (and needs the GPU)."""
    def off():
        raise RuntimeError("speech recognition is off in tests")
    monkeypatch.setattr("vf.core.asr.load_whisper", off)
