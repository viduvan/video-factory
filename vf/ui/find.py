"""Tìm VF Studio đang chạy, hoặc một cổng trống để mở."""
from __future__ import annotations
import json, socket, time, urllib.request
from pathlib import Path


def _busy(port: int) -> bool:
    with socket.socket() as s:
        s.settimeout(.5)
        return s.connect_ex(("127.0.0.1", port)) == 0


def _studio(port: int) -> str | None:
    """Thư mục dự án của VF Studio ở cổng này; None nếu là chương trình khác."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status", timeout=3) as r:
            return json.loads(r.read()).get("projects")
    except (OSError, ValueError, AttributeError):
        return None


def port(want: int, projects: Path) -> tuple[int, bool]:
    """(cổng, đã mở sẵn). Cổng bị chương trình khác dùng thì thử các cổng kế tiếp."""
    for p in range(want, want + 10):
        if not _busy(p):
            return p, False
        if _studio(p) == str(Path(projects).resolve()):
            return p, True
    raise SystemExit(f"Các cổng {want}–{want + 9} đều đang bận. Hãy chạy: vf ui --port <số khác>")


def wait(port: int, sec: float = 60) -> bool:
    end = time.monotonic() + sec
    while time.monotonic() < end:
        if _busy(port):
            return True
        time.sleep(.2)
    return False
