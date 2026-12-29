"""Ghi file an toàn: file tạm rồi đổi tên, giữ bản cũ, phát hiện file đã bị nơi khác sửa."""
from __future__ import annotations
import contextlib, fcntl, hashlib, json, os, shutil, tempfile, time
from pathlib import Path

KEEP = 20


class Conflict(RuntimeError):
    """File trên đĩa đã đổi so với lúc người dùng mở."""


def etag(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16] if path.exists() else "moi"


def read_json(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


@contextlib.contextmanager
def lock(folder: Path):
    """Khoá giữa các tiến trình (máy chủ web và tiến trình thu giọng cùng ghi một phim)."""
    d = folder / ".vfui"; d.mkdir(parents=True, exist_ok=True)
    with open(d / "khoa", "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


@contextlib.contextmanager
def temp_beside(path: Path):
    """File tạm cùng thư mục, cùng đuôi; người gọi tự đổi tên khi xong, còn sót thì được dọn."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tam_", suffix=path.suffix); os.close(fd)
    try:
        yield Path(tmp)
    finally:
        Path(tmp).unlink(missing_ok=True)


def _replace(path: Path, write) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tam_", suffix=path.suffix)
    os.close(fd)
    try:
        write(tmp)
        os.chmod(tmp, 0o644)
        os.replace(tmp, path)
    finally:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp)


def write_text(path: Path, text: str, expect: str | None = None, backup_in: Path | None = None) -> str:
    if expect is not None and etag(path) != expect:
        raise Conflict(f"{path.name} đã được sửa ở nơi khác sau khi bạn mở")
    if backup_in is not None and path.exists():
        d = backup_in / ".vfui" / "ban_cu"; d.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, d / f"{path.name}.{time.time_ns()}")
        for old in sorted(d.glob(f"{path.name}.*"))[:-KEEP]:
            old.unlink()
    _replace(path, lambda tmp: Path(tmp).write_text(text, encoding="utf-8"))
    return etag(path)


def write_json(path: Path, data, expect: str | None = None, backup_in: Path | None = None) -> str:
    return write_text(path, json.dumps(data, ensure_ascii=False, indent=1), expect, backup_in)


def copy(src: Path, dst: Path) -> None:
    _replace(dst, lambda tmp: shutil.copyfile(src, tmp))
