"""Wire project + LLM + plan + file-based human approvals."""
from __future__ import annotations
import atexit, hashlib, json
from pathlib import Path
from .. import config
from ..core import kho
from ..core.llm import CachedLLM, OllamaLLM, models, pick
from .base import Context
from .orchestrator import Orchestrator
from .teams import story_plan, docu_plan


def _hash_artifacts(rep) -> str:
    h = hashlib.sha256()
    for k in sorted(rep.artifacts):
        p = Path(rep.artifacts[k])
        h.update(k.encode()); h.update(p.read_bytes() if p.is_file() and p.stat().st_size < 50_000_000 else str(p).encode())
    return h.hexdigest()[:16]


def verdict(appr: dict, task: str, h: str) -> dict | None:
    """What the user decided about this exact version, now or earlier. A run replays from the first version,
    so a version sent back long ago must still count as sent back."""
    a = appr.get(task) or {}
    return next((x for x in [a, *a.get("truoc", [])] if x.get("hash") == h), None)


def file_gate(out: Path, auto: bool = False):
    appr_p, pend_p = out / "approvals.json", out / "pending_approval.json"

    def gate(task, rep, crits):
        if auto:
            return True, "auto-approve"
        h = _hash_artifacts(rep)
        appr = json.loads(appr_p.read_text(encoding="utf-8")) if appr_p.exists() else {}
        a = verdict(appr, task.id, h)
        if a:
            pend_p.unlink(missing_ok=True)
            return bool(a["ok"]), a.get("note", "")
        pend_p.write_text(json.dumps({"task": task.id, "hash": h, "check": [c.desc for c in crits],
                                      "artifacts": rep.artifacts, "metrics": rep.metrics}, ensure_ascii=False, indent=2),
                          encoding="utf-8")
        return None
    return gate


def decide(project: Path, ok: bool, note: str = "") -> str:
    proj = config.load(project); out = proj.p(proj.out_dir)
    pend = json.loads((out / "pending_approval.json").read_text(encoding="utf-8"))
    appr_p = out / "approvals.json"
    appr = json.loads(appr_p.read_text(encoding="utf-8")) if appr_p.exists() else {}
    old = appr.get(pend["task"]) or {}
    past = [x for x in [{k: v for k, v in old.items() if k != "truoc"}, *old.get("truoc", [])] if x and x.get("hash") != pend["hash"]]
    appr[pend["task"]] = {"ok": ok, "note": note or ("đã duyệt" if ok else "từ chối"), "hash": pend["hash"], **({"truoc": past} if past else {})}
    appr_p.write_text(json.dumps(appr, ensure_ascii=False, indent=2), encoding="utf-8")
    return pend["task"]


def build(project: Path, llm=None, auto_approve: bool = False):
    proj = config.load(project)
    out = proj.p(proj.out_dir); out.mkdir(parents=True, exist_ok=True)
    cache = kho.of(proj.root)
    if llm is None and proj.llm.provider == "ollama":
        llm = OllamaLLM(pick(proj.llm.model, models(proj.llm.host)), proj.llm.host, num_ctx=proj.llm.num_ctx)
        atexit.register(llm.unload)                             # trả VRAM khi đội agent xong việc
    if llm is not None:
        llm = CachedLLM(llm, cache, proj.llm.model)
    ctx = Context(proj, out, cache, llm)
    if proj.type == "story":
        tasks = story_plan(proj)
    else:
        d = proj.docu
        tasks = docu_plan(proj, d.topic or proj.name, d.sources, d.target_scenes)
    for f in ("run_state.json", "agent_log.jsonl"):
        (out / f).unlink(missing_ok=True)
    return Orchestrator(ctx, tasks, file_gate(out, auto_approve))
