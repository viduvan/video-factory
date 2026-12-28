"""Tải một video YouTube làm nguồn hình, kèm link, kênh, ngày tải để ghi nguồn. Quyền sử dụng do người dùng tự bảo đảm."""
from __future__ import annotations
import json, os, re, shutil, subprocess, sys, tempfile, threading, time
from pathlib import Path
from ..core.ffmpeg import has_video
from ..voice import files as F
from ..voice.store import Store
from .sua import add_source

LINK = re.compile(r"(?:https?://)?(?:(?:www\.|m\.)?youtube\.com/(?:watch\?(?:[^\s#]*&)?v=|shorts/|live/)|youtu\.be/)([\w-]{11})(?![\w-])\S*")


def video_id(link: str) -> str:
    m = LINK.fullmatch(link.strip())
    if not m:
        raise ValueError("Hãy dán link của một video YouTube")
    return m[1]


def tool(projects: Path) -> str:
    """yt-dlp mới nhất tìm được: biến VF_YTDLP, môi trường Python này, một dự án có sẵn, rồi tới bản của máy."""
    for p in (os.environ.get("VF_YTDLP"), Path(sys.executable).with_name("yt-dlp"), *sorted(Path(projects).glob("*/venv_ytdlp/bin/yt-dlp")), shutil.which("yt-dlp")):
        if p and Path(p).is_file():
            return str(p)
    raise ValueError("Máy chưa có yt-dlp. Hãy cài: pip install yt-dlp")


def download(store: Store, link: str, projects: Path, say=lambda **k: None) -> str:
    """Tải vào nguon/, thêm vào danh sách nguồn, trả về khoá nguồn."""
    store._writable(); vid = video_id(link); url = f"https://www.youtube.com/watch?v={vid}"
    raw = F.read_json(store.root / "phim.json", {}).get("nguon", {})
    if any((n.get("yt") or {}).get("link") == url and (store.root / n["file"]).is_file() for n in raw.values()):
        raise ValueError("Video này đã có trong danh sách nguồn")
    out = store.root / "nguon"; out.mkdir(exist_ok=True); say(done=0, total=100, msg="Đang hỏi YouTube")
    for d in out.glob(".tam_*"):                                                          # còn sót khi bấm Dừng giữa chừng
        if d.stat().st_mtime < time.time() - 6 * 3600:
            shutil.rmtree(d, ignore_errors=True)
    node = shutil.which("node")
    with tempfile.TemporaryDirectory(dir=out, prefix=".tam_") as t:
        cmd = [tool(projects), "--ignore-config", "--no-playlist", "--no-warnings", "--no-simulate", "--progress", "--newline", *(["--js-runtimes", f"node:{node}"] if node else []),
               "-f", "bv*[height<=1080][vcodec^=avc1]+ba[ext=m4a]/b[height<=1080][ext=mp4]/bv*[height<=1080]+ba/b[height<=1080]", "--merge-output-format", "mp4",
               "--progress-template", "download:TIEN %(progress._percent_str)s", "--print", "before_dl:TIN %(.{title,channel,uploader,upload_date,license})j", "-o", f"{t}/%(id)s.%(ext)s", "--", url]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True); info, part, last = {}, 0, -1.0
        err: list[str] = []; th = threading.Thread(target=lambda: err.extend(p.stderr), daemon=True); th.start()
        for line in p.stdout:
            if line.startswith("TIN "):
                info = json.loads(line[4:])
            elif m := re.match(r"TIEN\s+([\d.]+)%", line):
                x = float(m[1]); part += x < last; last = x                              # hình tải trước, tiếng sau
                say(done=min(97, int(x * .85) if not part else int(85 + x * .12)), total=100, msg=f"Đang tải {'tiếng' if part else 'hình'} {x:.0f}%")
        p.wait(); th.join(2); got = [f for f in Path(t).glob(f"{vid}.*") if f.suffix in (".mp4", ".mkv", ".webm")]
        if p.returncode or not got or not has_video(got[0]):
            why = next((re.sub(r"^ERROR:\s*(\[[^\]]+\]\s*)?([\w-]{11}:\s*)?", "", x).strip() for x in err if x.startswith("ERROR")), "không rõ lý do")
            raise ValueError(f"YouTube không cho tải: {why[:200]}")
        dst = out / got[0].name
        if dst.exists():
            dst = out / f"{vid}_{int(time.time())}{got[0].suffix}"
        got[0].replace(dst)
    who = info.get("channel") or info.get("uploader") or ""; day = info.get("upload_date") or ""
    return add_source(store, info.get("title") or vid, file=f"nguon/{dst.name}", ghi=f"Tư liệu: {who} (YouTube)" if who else "",
                      yt={"link": url, "kenh": who, "ten": info.get("title") or "", "ngay_dang": f"{day[6:]}/{day[4:6]}/{day[:4]}" if len(day) == 8 else "", "ngay_tai": time.strftime("%d/%m/%Y"), "giay_phep": info.get("license") or ""})
