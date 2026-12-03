"""One heavy model in VRAM at a time (16 GB). Agents wrap GPU work in `with gpu.slot(name):`."""
from __future__ import annotations
import threading
from contextlib import contextmanager
from .log import get

log = get("vf.gpu")
_lock = threading.Lock()
_owner: dict = {"name": None, "release": None}


@contextmanager
def slot(name: str, release=None):
    with _lock:
        if _owner["name"] not in (None, name) and _owner["release"]:
            log.info("GPU: unloading %s for %s", _owner["name"], name)
            try:
                _owner["release"]()
            except Exception as e:  # pragma: no cover
                log.warning("release failed: %s", e)
        _owner.update(name=name, release=release)
        yield
