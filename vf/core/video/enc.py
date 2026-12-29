"""Nén H.264 bằng NVENC của card NVIDIA để CPU rảnh; không có card hoặc card hết chỗ thì tự về libx264.

Đo 29/12/2026 (A5000 Laptop, 12 giây 1080p): libx264 crf 17 tốn 57 giây CPU, NVENC 3,4 giây CPU, độ giống bản gốc ngang nhau.
Ép dùng CPU: VF_ENCODER=cpu.
"""
from __future__ import annotations
import functools, os, re, subprocess
from dataclasses import dataclass
from ..ffmpeg import FFmpegError, run as ffmpeg
from ..log import get

log = get("vf.video")
GPU_FAULT = re.compile(r"nvenc|cuda|nvcuvid|cuvid|cannot load lib|no capable devices", re.I)


@dataclass(frozen=True)
class H264:
    """Đặt vào danh sách tham số ở chỗ của "-c:v …"; run() thay bằng bộ nén đang dùng được."""
    crf: int
    preset: str = "veryfast"       # chỉ libx264 dùng
    threads: int = 0

    def args(self, gpu: bool) -> list:
        if gpu:                                               # cq = crf + 4: cùng độ giống bản gốc, file lớn hơn khoảng 20–30%
            return ["-c:v", "h264_nvenc", "-preset", "p4", "-rc", "vbr", "-cq", self.crf + 4, "-b:v", 0, "-spatial-aq", 1, "-bf", 3,
                    "-b_ref_mode", "middle", "-rc-lookahead", 16, "-pix_fmt", "yuv420p"]
        return ["-c:v", "libx264", "-crf", self.crf, "-preset", self.preset, "-pix_fmt", "yuv420p", *(["-threads", self.threads] if self.threads else [])]


@functools.lru_cache(1)
def gpu() -> bool:
    """Card nén được H.264 với đúng các tham số ở trên; thử thật một lần mỗi tiến trình."""
    if os.environ.get("VF_ENCODER") == "cpu":
        return False
    p = subprocess.run([str(x) for x in ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=320x180:d=0.2", *H264(20).args(True), "-f", "null", "-"]],
                       capture_output=True, text=True)
    if p.returncode:
        log.info("Không dùng được NVENC, nén bằng CPU: %s", p.stderr.strip().split("\n")[-1][:200])
    return p.returncode == 0


def run(args: list) -> None:
    """Như ffmpeg.run, nhưng hiểu H264(...) trong args. Lỗi do card thì làm lại lệnh đó bằng CPU."""
    fill = lambda on: [y for a in args for y in (a.args(on) if isinstance(a, H264) else [a])]
    if gpu():
        try:
            return ffmpeg(fill(True))
        except FFmpegError as e:
            if not GPU_FAULT.search(str(e)):
                raise
            log.warning("NVENC lỗi, nén lại bằng CPU: %s", str(e).strip().split("\n")[-1][:200])
    ffmpeg(fill(False))
