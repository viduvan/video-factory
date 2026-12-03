"""Reviewer agent: judges 'reviewer' criteria with the local LLM (Qwen3-14B) against a rubric."""
from __future__ import annotations
import json
from pathlib import Path
from .base import Agent, Report, Task, Criterion, Context, register

SYS = ("Bạn là biên tập viên kiểm duyệt khắt khe cho kênh video lịch sử và truyện nghe tiếng Việt. "
       "Chấm từng tiêu chí ĐẠT/KHÔNG ĐẠT dựa trên bằng chứng trong nội dung. Nếu không đạt, nêu lý do cụ thể "
       "và yêu cầu sửa có thể làm được ngay. Trả về JSON: "
       '{"results":[{"id":"...","passed":true|false,"reason":"...","fix":"..."}]}')


@register
class Reviewer(Agent):
    name = "reviewer"
    role = "Kiểm duyệt nội dung bằng LLM theo tiêu chí (rubric), trả ĐẠT/KHÔNG ĐẠT + yêu cầu sửa"
    uses_llm = True
    max_chars = 12000

    def review(self, criteria: list[Criterion], report: Report, ctx: Context) -> dict[str, dict]:
        if not criteria:
            return {}
        material = []
        for k, v in report.artifacts.items():
            p = Path(v)
            if p.suffix in (".json", ".jsonl", ".txt", ".md", ".srt") and p.exists():
                material.append(f"### {k} ({p.name})\n{p.read_text(encoding='utf-8')[: self.max_chars]}")
        material.append("### metrics\n" + json.dumps(report.metrics, ensure_ascii=False)[:2000])
        user = ("TIÊU CHÍ:\n" + "\n".join(f"- {c.id}: {c.desc}" for c in criteria)
                + "\n\nNỘI DUNG CẦN CHẤM:\n" + "\n\n".join(material))
        if ctx.llm is None:
            return {c.id: {"passed": True, "reason": "no LLM configured – skipped", "judge": "reviewer"} for c in criteria}
        res = ctx.llm.chat_json(SYS, user)
        out = {}
        by_id = {r.get("id"): r for r in res.get("results", [])}
        for c in criteria:
            r = by_id.get(c.id, {"passed": False, "reason": "reviewer gave no verdict"})
            out[c.id] = {"passed": bool(r.get("passed")), "reason": f"{r.get('reason','')} | sửa: {r.get('fix','')}".strip(" |"),
                         "judge": "reviewer"}
        return out
