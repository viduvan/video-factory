"""Wire project + LLM + plan + file-based human approvals."""
from __future__ import annotations
import hashlib, json
from pathlib import Path
from .. import config
from ..core.cache import Cache
from ..core.llm import OllamaLLM, CachedLLM
from .base import Context
from .orchestrator import Orchestrator
from .teams import story_plan, docu_plan


def _hash_artifacts(rep) -> str:
    h = hashlib.sha256()
    for k in sorted(rep.artifacts):
        p = Path(rep.artifacts[k])
        h.update(k.encode()); h.update(p.read_bytes() if p.is_file() and p.stat().st_size < 50_000_000 else str(p).encode())
    return h.hexdigest()[:16]


def file_gate(out: Path, auto: bool = False):
    appr_p, pend_p = out / "approvals.json", out / "pending_approval.json"

    def gate(task, rep, crits):
        if auto:
            return True, "auto-approve"
        h = _hash_artifacts(rep)
        appr = json.loads(appr_p.read_text(encoding="utf-8")) if appr_p.exists() else {}
        a = appr.get(task.id)
        if a and a.get("hash") == h:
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
    appr[pend["task"]] = {"ok": ok, "note": note or ("đã duyệt" if ok else "từ chối"), "hash": pend["hash"]}
    appr_p.write_text(json.dumps(appr, ensure_ascii=False, indent=2), encoding="utf-8")
    return pend["task"]


def build(project: Path, llm=None, auto_approve: bool = False):
    proj = config.load(project)
    out = proj.p(proj.out_dir); out.mkdir(parents=True, exist_ok=True)
    cache = Cache(proj.p(proj.cache_dir))
    if llm is None and proj.llm.provider == "ollama":
        llm = OllamaLLM(proj.llm.model, proj.llm.host, num_ctx=proj.llm.num_ctx)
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
