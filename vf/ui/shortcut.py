"""Biểu tượng mở nhanh trên Linux (GNOME, KDE…): một mục trong danh sách ứng dụng và một biểu tượng ngoài màn hình."""
from __future__ import annotations
import os, shutil, subprocess, sys
from pathlib import Path

REPO, NAME = Path(__file__).resolve().parents[2], "vf-studio.desktop"


def _quote(s) -> str:
    """Tham số trong dòng Exec: \\ " ` $ phải được thoát hai lớp, % viết đôi."""
    s = str(s)
    for c in '\\"`$':
        s = s.replace(c, "\\" + c)
    return '"' + s.replace("\\", "\\\\").replace("%", "%%") + '"'


def entry() -> str:
    return "\n".join(["[Desktop Entry]", "Type=Application", "Version=1.0", "Name=VF Studio", "Comment=Dựng truyện audio và phim tư liệu trên máy này",
                      f"Exec={_quote(REPO / 'scripts/mo_vf_studio.sh')} {_quote(sys.executable)}", f"Icon={REPO / 'vf/ui/static/icon.svg'}",
                      "Terminal=true", "Categories=AudioVideo;AudioVideoEditing;", "StartupNotify=false", ""])


def desktop_dir() -> Path | None:
    try:
        p = Path(subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True, timeout=5).stdout.strip())
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p if p.is_absolute() and p.is_dir() and p != Path.home() else None


def install() -> list[Path]:
    """Tạo hoặc cập nhật hai biểu tượng; trả về các file đã ghi."""
    apps = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "applications"; apps.mkdir(parents=True, exist_ok=True); out = []
    for d in filter(None, (apps, desktop_dir())):
        f = d / NAME; f.write_text(entry(), encoding="utf-8"); f.chmod(0o755); out.append(f)
    if len(out) > 1 and shutil.which("gio"):                               # GNOME chỉ mở biểu tượng ngoài màn hình khi đã được tin cậy
        subprocess.run(["gio", "set", str(out[1]), "metadata::trusted", "true"], capture_output=True)
    return out
