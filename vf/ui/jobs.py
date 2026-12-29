"""Hàng đợi: mỗi lúc một việc, chạy trong tiến trình GPU riêng; lưu ra đĩa để biết việc nào bị ngắt."""
from __future__ import annotations
import contextlib, json, os, signal, subprocess, sys, threading, time, uuid
from pathlib import Path
from ..core.log import get
from ..voice.files import read_json, write_json

log = get("vf.ui")
IDLE_S = 300            # giữ model 5 phút sau việc cuối
ACTIVE = ("cho", "chay")
# Mỗi loại việc thuộc một "làn" model. Đổi làn thì tắt tiến trình cũ để trả VRAM; làn rỗng không cần GPU.
LANE = {"thu": "giong", "nhanh": "giong", "nghe_thu": "giong", "vai": "qwen", "dang": "qwen", "anh": "anh", "nhac": "nhac", "xuat": "", "xem_thu": "", "tai": "", "nhap": "", "vf": "vf"}
# VRAM trống tối thiểu, MB (đo 28/12/2026: VieNeu + Whisper 3 GB, Qwen3-14B 11,3 GB, Qwen3-8B 6,2 GB, FLUX.2-klein 5,5 GB, Stable Audio 3,6 GB)
NEED_MB = {"giong": 4000, "qwen": 7500, "anh": 12000, "nhac": 4500}
KEEPS = ("giong", "anh", "qwen")                                                     # làn giữ model trong tiến trình giữa hai việc
RUNTIME = ("title", "status", "done", "total", "errors", "msg", "created", "res")
CUT = "Bị ngắt khi VF Studio tắt. Làm lại sẽ bỏ qua phần đã xong"


def gpu() -> dict | None:
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                           capture_output=True, text=True, timeout=5)
        used, total = (int(x) for x in r.stdout.splitlines()[0].split(","))
        return {"used": used, "total": total}
    except Exception:
        return None


def _signal(p: subprocess.Popen, sig: int) -> None:
    with contextlib.suppress(ProcessLookupError):
        os.killpg(p.pid, sig)                                                     # tiến trình GPU là trưởng nhóm của mọi tiến trình con


class Queue:
    def __init__(self, projects: Path, start: bool = True):
        self.projects = Path(projects); self.dir = self.projects / "_studio"; self.path = self.dir / "viec.json"
        self.jobs: list[dict] = read_json(self.path, [])
        self.cv = threading.Condition(threading.RLock())
        self.proc: subprocess.Popen | None = None; self.lane = ""
        self.idle_since = time.monotonic(); self.closed = False
        for j in self.jobs:
            if j["status"] in ACTIVE:
                j.update(status="ngat", msg=CUT)
        self.thread = threading.Thread(target=self._loop, daemon=True)
        if start:
            self.thread.start()

    # ---------- lệnh từ giao diện ----------
    def add(self, kind: str, project: str, title: str, **params) -> dict:
        with self.cv:
            if any(j["status"] in ACTIVE and j["kind"] == kind and j["project"] == project and all(j.get(k) == v for k, v in params.items()) for j in self.jobs):
                raise ValueError("Việc này đã có trong hàng đợi")
            j = {"id": uuid.uuid4().hex[:10], "kind": kind, "project": project, "title": title, "status": "cho", "done": 0,
                 "total": len(params.get("ids", [])) or 1, "errors": [], "msg": "", "created": time.strftime("%Y-%m-%d %H:%M:%S"), **params}
            self.jobs.append(j); self._save(); self.cv.notify_all()
            return dict(j)

    def list(self) -> list[dict]:
        with self.cv:
            return [{k: v for k, v in j.items() if k != "ids"} for j in self.jobs]

    def stop(self, jid: str) -> None:
        with self.cv:
            j = self._get(jid)
            if j["status"] == "cho":
                j.update(status="dung", msg="Đã bỏ khỏi hàng đợi")
            elif j["status"] == "chay":
                j.update(status="dung", msg=f"Đã dừng, giữ {j['done']} câu đã xong" if j["kind"] == "thu" else "Đã dừng, giữ các câu đã thu" if j["kind"] == "nhanh" else "Đã dừng")
                self._kill()
            self._save(); self.cv.notify_all()

    def move(self, jid: str, delta: int) -> None:
        with self.cv:
            j = self._get(jid)
            wait = [k for k, x in enumerate(self.jobs) if x["status"] == "cho"]
            a = self.jobs.index(j)
            if a in wait:
                b = wait[max(0, min(len(wait) - 1, wait.index(a) + (1 if delta > 0 else -1)))]
                self.jobs[a], self.jobs[b] = self.jobs[b], self.jobs[a]
                self._save()

    def busy_ids(self, project: str) -> set[str]:
        with self.cv:
            return {i for j in self.jobs if j["project"] == project and j["status"] in ACTIVE for i in j.get("ids", [])[j["done"]:]}

    def active(self, project: str) -> bool:
        with self.cv:
            return any(j["project"] == project and j["status"] in ACTIVE for j in self.jobs)

    def drop(self, project: str) -> None:
        """Bỏ các việc đã qua của một dự án vừa xoá."""
        with self.cv:
            self.jobs = [j for j in self.jobs if j["project"] != project or j["status"] in ACTIVE]; self._save()

    def close(self) -> None:
        with self.cv:
            self.closed = True; self._kill(); self.cv.notify_all()
        if self.thread.is_alive():
            self.thread.join(10)
        with self.cv:
            for j in self.jobs:
                if j["status"] in ACTIVE:
                    j.update(status="ngat", msg=CUT)
            self._save()

    # ---------- bên trong ----------
    def _get(self, jid: str) -> dict:
        for j in self.jobs:
            if j["id"] == jid:
                return j
        raise KeyError(jid)

    def _save(self) -> None:
        old = [j for j in self.jobs if j["status"] not in ACTIVE][:-50]          # chỉ giữ 50 việc đã xong gần nhất
        self.jobs = [j for j in self.jobs if j not in old]
        write_json(self.path, self.jobs)

    def _kill(self) -> None:
        p, self.proc = self.proc, None
        if p and p.poll() is None:
            _signal(p, signal.SIGTERM)
            with contextlib.suppress(subprocess.TimeoutExpired):
                p.wait(5)
            _signal(p, signal.SIGKILL)                                            # cả ffmpeg, Ollama, Stable Audio còn sót
            p.wait(5)

    def _spawn(self) -> subprocess.Popen:
        self.dir.mkdir(parents=True, exist_ok=True)
        logf = self.dir / "tien_trinh.log"
        if logf.exists() and logf.stat().st_size > 5_000_000:
            logf.replace(self.dir / "tien_trinh.cu.log")
        with open(logf, "a", encoding="utf-8") as err:
            return subprocess.Popen([sys.executable, "-m", "vf.ui.worker", str(self.projects)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=err, text=True, encoding="utf-8", bufsize=1, cwd=Path(__file__).resolve().parents[2],
                                    start_new_session=True)

    def _room(self, need: int) -> str:
        """Lý do chưa nạp được model, hoặc rỗng."""
        g = None if os.environ.get("VF_VOICE_ENGINE") == "dummy" else gpu()
        if g and g["total"] - g["used"] < need:
            return f"Chờ GPU: chương trình khác đang dùng {g['used'] / 1024:.1f}/{g['total'] / 1024:.0f} GB"
        return ""

    def _loop(self) -> None:
        while True:
            with self.cv:
                if self.closed:
                    return
                job = next((j for j in self.jobs if j["status"] == "cho"), None)
                if job is None:
                    if self.proc and time.monotonic() - self.idle_since > IDLE_S:
                        self._kill()
                    self.cv.wait(5); continue
                lane = LANE[job["kind"]]
                if lane and lane != self.lane:
                    self._kill()
                alive = self.proc is not None and self.proc.poll() is None
            why = self._room(job.get("mb", NEED_MB.get(lane, 0))) if lane and not (alive and lane in KEEPS) else ""
            with self.cv:
                if self.closed or job["status"] != "cho":
                    continue
                if why:
                    if job["msg"] != why:
                        job["msg"] = why; self._save()
                    self.cv.wait(5); continue
                job.update(status="chay", msg=""); self._save()
                if not alive:
                    self.proc = self._spawn(); self.lane = lane
                p = self.proc
            try:
                self._run(job, p)
            except Exception as e:
                log.exception("việc %s", job["id"])
                with self.cv:
                    if job["status"] == "chay":
                        job.update(status="loi", msg=str(e)[:300])
            with self.cv:
                self.idle_since = time.monotonic(); self._save()

    def _run(self, job: dict, p: subprocess.Popen) -> None:
        try:
            p.stdin.write(json.dumps({k: v for k, v in job.items() if k not in RUNTIME}, ensure_ascii=False) + "\n")
        except (BrokenPipeError, ValueError, OSError):
            pass                                                                  # tiến trình đã chết: vòng dưới báo lỗi
        for line in p.stdout:
            e = json.loads(line)
            with self.cv:
                if job["status"] != "chay":
                    return
                if e["ev"] == "msg":
                    job["msg"] = e["msg"]
                elif e["ev"] == "ready":
                    job["msg"] = ""
                elif e["ev"] == "step":
                    job.update(done=e["done"], total=max(1, e["total"]), msg=e["msg"])
                elif e["ev"] == "line":
                    job["done"] += 1
                    if e.get("error"):
                        job["errors"].append({"id": e["id"], "msg": e["error"]})
                elif e["ev"] == "end":
                    if e["ok"]:
                        job.update(status="xong", done=job["total"], msg=f"{len(job['errors'])} câu lỗi" if job["errors"] else e.get("msg", ""), res=e.get("res"))
                    else:
                        job.update(status="loi", msg=e["msg"])
                    return
                if e["ev"] != "line" or job["done"] % 20 == 0:
                    self._save()
        with self.cv:
            if job["status"] == "chay":
                self.proc = None
                if self.closed:
                    job.update(status="ngat", msg=CUT); return
                job.update(status="loi", msg="Tiến trình dừng đột ngột, xem projects/_studio/tien_trinh.log")
