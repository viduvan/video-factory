from __future__ import annotations
import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Callable, Literal, Optional

Judge = Literal["auto", "reviewer", "human"]


@dataclass
class Criterion:
    """One acceptance rule. auto: python check on the report; reviewer: LLM rubric; human: pause for approval."""
    id: str
    desc: str
    judge: Judge = "auto"
    check: Optional[Callable[["Report", "Context"], bool]] = field(default=None, repr=False)
    rework: Optional[str] = None          # task id to send back to if this fails (default: the task itself)


@dataclass
class Task:
    id: str
    agent: str
    brief: str                            # what the orchestrator asks for, in plain words
    inputs: dict = field(default_factory=dict)
    criteria: list[Criterion] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)
    max_attempts: int = 3
    attempt: int = 0
    feedback: list[str] = field(default_factory=list)   # accumulated rework notes
    status: str = "pending"               # pending|running|done|failed|waiting_human|skipped


@dataclass
class Report:
    task_id: str
    agent: str
    ok: bool = True
    artifacts: dict[str, str] = field(default_factory=dict)
    metrics: dict[str, Any] = field(default_factory=dict)
    notes: str = ""
    wait: bool = False            # True = blocked on outside work (clips, AI Studio audio); not a failure
    checks: dict[str, dict] = field(default_factory=dict)   # criterion id -> {passed, reason, judge}

    def to_json(self):
        return asdict(self)


class Context:
    """Blackboard shared by all agents of one run."""
    def __init__(self, proj, out: Path, cache, llm=None):
        self.proj, self.out, self.cache, self.llm = proj, out, cache, llm
        self.state: dict[str, Any] = {}           # in-memory data passed between agents
        self.reports: dict[str, Report] = {}

    def artifact(self, task_id: str, key: str) -> Optional[str]:
        r = self.reports.get(task_id)
        return r.artifacts.get(key) if r else None

    def save_json(self, name: str, obj) -> Path:
        p = self.out / name
        p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        return p


class Agent:
    name = "base"
    role = ""                                     # one-line job description (Vietnamese)
    uses_llm = False

    def run(self, task: Task, ctx: Context) -> Report:   # pragma: no cover
        raise NotImplementedError

    def report(self, task: Task, **kw) -> Report:
        return Report(task_id=task.id, agent=self.name, **kw)


_REG: dict[str, Agent] = {}


def register(cls):
    _REG[cls.name] = cls()
    return cls


def get_agent(name: str) -> Agent:
    return _REG[name]


def all_agents() -> dict[str, Agent]:
    return dict(_REG)
