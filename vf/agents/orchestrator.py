"""Orchestrator (điều phối): runs the task DAG, checks every acceptance criterion,
sends precise rework requests (to the task itself or to an upstream task), escalates to a human when stuck."""
from __future__ import annotations
import json, time, traceback
from pathlib import Path
from typing import Callable, Optional
from .base import Context, Report, Task, get_agent
from .reviewer import Reviewer
from ..core.log import get

log = get("vf.orchestrator")
HumanGate = Callable[[Task, Report, list], Optional[tuple[bool, str]]]   # None = wait for human


class Orchestrator:
    def __init__(self, ctx: Context, tasks: list[Task], human_gate: Optional[HumanGate] = None):
        self.ctx, self.human_gate = ctx, human_gate
        self.tasks = {t.id: t for t in tasks}
        self.reviewer = Reviewer()
        self.log_path = ctx.out / "agent_log.jsonl"
        self.state_path = ctx.out / "run_state.json"
        self._asked: set[tuple[str, str]] = set()

    # ---------- bookkeeping ----------
    def _event(self, **kw):
        kw["t"] = time.strftime("%H:%M:%S")
        with open(self.log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(kw, ensure_ascii=False, default=str) + "\n")

    def _persist(self):
        self.ctx.save_json(self.state_path.name, {
            "tasks": {k: {"status": t.status, "attempt": t.attempt, "feedback": t.feedback} for k, t in self.tasks.items()},
            "reports": {k: r.to_json() for k, r in self.ctx.reports.items()}})

    def _downstream(self, tid: str) -> set[str]:
        out, frontier = set(), {tid}
        while frontier:
            nxt = {k for k, t in self.tasks.items() if set(t.depends_on) & frontier} - out
            out |= nxt; frontier = nxt
        return out

    # ---------- main loop ----------
    def run(self) -> dict:
        while True:
            ready = [t for t in self.tasks.values() if t.status == "pending"
                     and all(self.tasks[d].status == "done" for d in t.depends_on)]
            if not ready:
                break
            for t in ready:
                self._execute(t)
                self._persist()
                if t.status == "waiting_human":
                    return self.summary()
        return self.summary()

    def summary(self) -> dict:
        s = {k: f"{t.status} (lần {t.attempt})" for k, t in self.tasks.items()}
        self._event(type="summary", tasks=s)
        return s

    def _execute(self, t: Task):
        agent = get_agent(t.agent)
        t.attempt += 1; t.status = "running"
        log.info("▶ %s → %s (lần %d)%s", t.id, agent.name, t.attempt, f" | yêu cầu sửa: {t.feedback[-1]}" if t.feedback else "")
        self._event(type="assign", task=t.id, agent=agent.name, attempt=t.attempt, brief=t.brief, feedback=t.feedback[-3:])
        try:
            rep = agent.run(t, self.ctx)
        except Exception as e:
            rep = Report(t.id, agent.name, ok=False, notes=f"{type(e).__name__}: {e}")
            self._event(type="error", task=t.id, trace=traceback.format_exc()[-1500:])

        if rep.wait:                               # blocked on outside work: pause, don't burn an attempt
            t.attempt -= 1; t.status = "waiting_human"; self.ctx.reports[t.id] = rep
            self._event(type="waiting_input", task=t.id, notes=rep.notes, metrics=rep.metrics)
            log.info("⏸ %s chờ đầu vào bên ngoài: %s", t.id, rep.notes)
            return
        # 1) auto checks (skipped when the agent itself crashed -> it reworks itself)
        for c in (t.criteria if rep.ok else []):
            if c.judge == "auto" and c.check:
                try:
                    ok = bool(c.check(rep, self.ctx)); why = "" if ok else c.desc
                except Exception as e:
                    ok, why = False, f"check error: {e}"
                rep.checks[c.id] = {"passed": ok, "reason": why, "judge": "auto"}
        # 2) LLM reviewer (only if auto checks passed – don't waste GPU time)
        auto_failed = any(not v["passed"] for v in rep.checks.values()) or not rep.ok
        rev = [c for c in t.criteria if c.judge == "reviewer"]
        if rev and not auto_failed:
            rep.checks.update(self.reviewer.review(rev, rep, self.ctx))
        # 3) human gate
        hum = [c for c in t.criteria if c.judge == "human"]
        if hum and not any(not v["passed"] for v in rep.checks.values()) and rep.ok:
            verdict = self.human_gate(t, rep, hum) if self.human_gate else None
            if verdict is None:
                t.status = "waiting_human"; self.ctx.reports[t.id] = rep
                self._event(type="waiting_human", task=t.id, criteria=[c.desc for c in hum], artifacts=rep.artifacts)
                log.info("⏸ %s chờ người duyệt: %s", t.id, "; ".join(c.desc for c in hum))
                return
            ok, note = verdict
            for c in hum:
                rep.checks[c.id] = {"passed": ok, "reason": note, "judge": "human"}

        failed = [c for c in t.criteria if c.id in rep.checks and not rep.checks[c.id]["passed"]]
        if rep.ok and not failed:
            t.status = "done"; self.ctx.reports[t.id] = rep
            self._event(type="accept", task=t.id, metrics=rep.metrics)
            log.info("✔ %s đạt", t.id)
            return
        self._rework(t, rep, failed)

    def _rework(self, t: Task, rep: Report, failed):
        notes = [f"[{c.id}] {rep.checks[c.id]['reason'] or c.desc}" for c in failed]
        if not rep.ok:
            notes.insert(0, f"[run] {rep.notes}")
        by_target: dict[str, list[str]] = {}
        for c in failed:
            by_target.setdefault(c.rework or t.id, []).append(f"[{c.id}] {rep.checks[c.id]['reason'] or c.desc}")
        if not rep.ok:
            by_target.setdefault(t.id, []).insert(0, f"[run] {rep.notes}")
        self._event(type="reject", task=t.id, reasons=notes, metrics=rep.metrics)
        log.info("✘ %s chưa đạt: %s", t.id, " | ".join(notes)[:300])
        by_human = bool(failed) and rep.ok and all(rep.checks[c.id]["judge"] == "human" for c in failed)
        for target, msgs in by_target.items():
            tt = self.tasks[target]
            if by_human and (ask := (t.id, " ; ".join(msgs))) not in self._asked:      # a new wish of the user is not a failed attempt
                self._asked.add(ask); tt.max_attempts += 1
            # carry evidence (e.g. bad line ids) to the upstream worker
            tt.inputs.setdefault("rework_evidence", {}).update(rep.metrics.get("rework_evidence", {}))
            if tt.attempt >= tt.max_attempts:
                tt.status = "failed"
                self._event(type="give_up", task=target, reasons=msgs)
                log.error("■ %s hết lượt làm lại (%d) → cần người xử lý", target, tt.max_attempts)
                continue
            tt.feedback.append(" ; ".join(msgs))
            tt.status = "pending"
            for d in self._downstream(target):
                if self.tasks[d].status in ("done", "running", "failed"):
                    self.tasks[d].status = "pending"
            if target != t.id:
                t.status = "pending"
