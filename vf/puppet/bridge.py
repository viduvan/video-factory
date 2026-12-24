"""Load the third-party puppet engine (third_party/2d-long-form/) without changing it, then add the Vietnamese pack on top."""
from __future__ import annotations
import importlib, os, sys
from pathlib import Path

ENGINE_ENV = "VF_PUPPET_ENGINE"


def engine_dir() -> Path:
    return Path(os.environ.get(ENGINE_ENV) or Path(__file__).resolve().parents[2] / "third_party" / "2d-long-form").resolve()


def load(res: int = 1080):
    """Return the engine's render module. Output size and language are fixed at first import, so one process = one size."""
    d = engine_dir()
    if not (d / "engine" / "render.py").exists():
        raise RuntimeError(f"không thấy engine nhân vật 2D ở {d} – đặt thư mục 2d-long-form vào third_party/ hoặc trỏ {ENGINE_ENV}")
    os.environ.update(RM_RES=str(res), RM_LANG="vi")
    if str(d) not in sys.path:
        sys.path.append(str(d))
    kit = importlib.import_module("engine.kit")
    if kit.RES != res:
        raise RuntimeError(f"engine đã nạp ở {kit.RES}p, không đổi sang {res}p trong cùng một tiến trình")
    from . import vn
    vn.register()
    return importlib.import_module("engine.render")


def render_one(args):
    """Pool worker. A spawned process starts clean, so the pack has to be registered again."""
    project_dir, index, res, brand = args
    render = load(res)
    from . import vn
    vn.set_brand(*brand)
    return render.render_shot((project_dir, index))
