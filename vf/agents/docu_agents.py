"""Agents for the documentary line (ĐKNT-style)."""
from __future__ import annotations
import json
from pathlib import Path
from .base import Agent, register
from ..core.llm import a_list, an_object
from ..docu.schema import Script
from ..docu.clips import export_prompts


TEXT = {"type": "string"}
FACTS = an_object({"facts": a_list(an_object({"claim": TEXT, "source": TEXT, "quote": TEXT, "uncertain": {"type": "boolean"}}), 40)})


def script_shape(n: int) -> dict:
    """Khuôn kịch bản: model nhỏ hay viết sai kiểu (onscreen là chuỗi trần) nên phải ép theo Script."""
    words, named = an_object({"text": TEXT, "at": {"type": "number"}}), {"type": "object", "additionalProperties": TEXT}
    scene = an_object({"id": TEXT, "mood": TEXT, "veo_prompt": TEXT, "bible": a_list(TEXT, 4), "narration": a_list(words, 2),
                       "dialog": a_list(an_object({"role": TEXT, "text": TEXT, "at": {"type": "number"}}), 2), "onscreen": a_list(an_object({"text": TEXT}), 1)})
    return an_object({"title": TEXT, "bible": an_object({"characters": named, "places": named, "style": TEXT}), "scenes": a_list(scene, n, 1)})


def once(scenes: list) -> list:
    """Ít dữ kiện thì model nhỏ chép lại cảnh cũ cho đủ số: chỉ giữ lần đầu của mỗi lời dẫn + thoại."""
    seen, out = set(), []
    for s in scenes:
        said = " ".join(x.text for x in [*s.narration, *s.dialog]).lower().strip()
        if not said or said not in seen:
            out.append(s)
        seen.add(said)
    return out


def _script_path(ctx) -> Path:
    return ctx.proj.p(ctx.proj.docu.scenes)


@register
class ResearchAgent(Agent):
    name = "research"
    role = "Tổng hợp dữ kiện lịch sử từ tài liệu nguồn người dùng cung cấp → factsheet có trích nguồn"
    uses_llm = True
    SYS = ("Bạn là trợ lý nghiên cứu lịch sử. CHỈ dùng thông tin có trong tài liệu được cung cấp, không bịa. "
           "Mỗi dữ kiện kèm nguồn (tên tài liệu + trích đoạn ngắn). Đánh dấu 'uncertain': true nếu các nguồn mâu thuẫn. "
           'Trả về JSON {"facts":[{"claim":"...","source":"...","quote":"...","uncertain":false}]}.')

    def run(self, task, ctx):
        srcs = [ctx.proj.p(s) for s in task.inputs.get("sources", [])]
        docs = "\n\n".join(f"### {p.name}\n{p.read_text(encoding='utf-8')[:6000]}" for p in srcs if p.exists())
        fb = ("\nYÊU CẦU SỬA: " + task.feedback[-1]) if task.feedback else ""
        res = ctx.llm.chat_json(self.SYS, f"Chủ đề: {task.inputs.get('topic', ctx.proj.name)}{fb}\n\nTÀI LIỆU:\n{docs}", shape=FACTS)
        facts = res.get("facts", [])
        p = ctx.save_json("factsheet.json", facts)
        ctx.state["facts"] = facts
        return self.report(task, artifacts={"factsheet": str(p)},
                           metrics={"facts": len(facts), "unsourced": sum(1 for f in facts if not f.get("source")),
                                    "uncertain": sum(1 for f in facts if f.get("uncertain"))})


@register
class ScriptAgent(Agent):
    name = "script"
    role = "Viết kịch bản phân cảnh scenes.json (lời dẫn, thoại giọng Bắc, chữ màn hình, prompt hình) chỉ từ factsheet"
    uses_llm = True
    SYS = ("Bạn là biên kịch phim tư liệu ngắn tiếng Việt cho giáo viên và học sinh. Chỉ dùng dữ kiện trong factsheet. "
           "Mỗi cảnh ~8 giây; lời dẫn ≤ 22 từ/cảnh; thoại ngắn, tự nhiên, từ ngữ miền Bắc; chữ màn hình ≤ 6 từ. "
           "Mỗi cảnh nói một ý mới, theo mạch mở – diễn biến – kết; không lặp lại lời dẫn hay thoại của cảnh trước. Hết dữ kiện thì dừng, ít cảnh hơn mục tiêu cũng được. "
           "veo_prompt mô tả hình ảnh bằng tiếng Anh, không chứa chữ viết trong khung hình. "
           "Trả về JSON đúng schema: {\"title\":\"...\",\"bible\":{\"characters\":{},\"places\":{},\"style\":\"...\"},"
           "\"scenes\":[{\"id\":\"S01\",\"mood\":\"...\",\"veo_prompt\":\"...\",\"bible\":[],\"narration\":[{\"text\":\"...\",\"at\":0.5}],"
           "\"dialog\":[{\"role\":\"...\",\"text\":\"...\",\"at\":1.0}],\"onscreen\":[{\"text\":\"...\"}]}]}")

    def run(self, task, ctx):
        facts = ctx.state.get("facts") or json.loads((ctx.out / "factsheet.json").read_text(encoding="utf-8"))
        n = task.inputs.get("scenes", 30)
        fb = ("\nYÊU CẦU SỬA: " + task.feedback[-1]) if task.feedback else ""
        res = ctx.llm.chat_json(self.SYS, f"Số cảnh mục tiêu: {n}{fb}\nFACTSHEET:\n{json.dumps(facts, ensure_ascii=False)}",
                                temperature=0.5, shape=script_shape(n))
        script = Script.model_validate(res)            # schema violation -> exception -> rework
        wrote, script.scenes = len(script.scenes), once(script.scenes)
        p = _script_path(ctx)
        p.write_text(script.model_dump_json(indent=2), encoding="utf-8")
        narr = sum(len(x.text.split()) for s in script.scenes for x in s.narration)
        return self.report(task, artifacts={"scenes": str(p)},
                           metrics={"scenes": len(script.scenes), "repeated": wrote - len(script.scenes), "narration_words": narr,
                                    "est_seconds": len(script.scenes) * 8})


@register
class TranslatorAgent(Agent):
    name = "translate"
    role = "Dịch lời dẫn, thoại, chữ màn hình sang tiếng Anh (giữ nguyên tên riêng tiếng Việt)"
    uses_llm = True
    SYS = ("Dịch sang tiếng Anh tự nhiên, ngắn gọn cho phụ đề. Giữ nguyên tên riêng và địa danh tiếng Việt có dấu. "
           'Trả về JSON {"items":[{"key":"...","en":"..."}]}.')

    def run(self, task, ctx):
        p = _script_path(ctx)
        sc = Script.model_validate_json(p.read_text(encoding="utf-8"))
        items = {}
        for s in sc.scenes:
            for kind in ("narration", "dialog", "onscreen"):
                for i, x in enumerate(getattr(s, kind)):
                    items[f"{s.id}|{kind}|{i}"] = x
        fb = ("\nYÊU CẦU SỬA: " + task.feedback[-1]) if task.feedback else ""
        res = ctx.llm.chat_json(self.SYS, fb + "\n" + "\n".join(f"{k}: {x.text}" for k, x in items.items()),
                                shape=an_object({"items": a_list(an_object({"key": {"type": "string", "enum": list(items)}, "en": TEXT}), len(items), len(items))}))
        for it in res.get("items", []):
            if it.get("key") in items:
                items[it["key"]].en = it.get("en")
        p.write_text(sc.model_dump_json(indent=2), encoding="utf-8")
        missing = [k for k, x in items.items() if not x.en]
        (ctx.out / "translation_review.txt").write_text("\n".join(f"{x.text}\n→ {x.en}\n" for x in items.values()), encoding="utf-8")
        return self.report(task, artifacts={"scenes": str(p), "review": str(ctx.out / "translation_review.txt")},
                           metrics={"items": len(items), "missing": len(missing)})


@register
class ClipAgent(Agent):
    name = "clips"
    role = "Xuất prompt Veo (bible ghép sẵn) và kiểm đủ clip trong thư mục clips/ (tạo thủ công trên Flow)"

    def run(self, task, ctx):
        sc = Script.model_validate_json(_script_path(ctx).read_text(encoding="utf-8"))
        prompts = export_prompts(sc, ctx.out / "veo_prompts.txt")
        cdir = ctx.proj.p(ctx.proj.docu.clips_dir)
        missing = [s.id for s in sc.scenes if not (Path(s.clip) if s.clip else cdir / f"{s.id}.mp4").exists()]
        return self.report(task, wait=bool(missing), artifacts={"prompts": str(prompts)},
                           notes=f"thiếu clip: {missing}" if missing else "",
                           metrics={"scenes": len(sc.scenes), "missing": len(missing), "missing_ids": missing})


@register
class DocuEditorAgent(Agent):
    name = "docu_editor"
    role = "Dựng phim tư liệu: hoà hình, lồng tiếng giọng Bắc, nhạc theo mood, phụ đề VI/EN, logo"

    def run(self, task, ctx):
        from ..docu.pipeline import run_docu
        from ..core.tts import InboxPending
        try:
            res = run_docu(ctx.proj)
        except InboxPending as e:
            return self.report(task, wait=True, artifacts={"requests": e.manifest},
                               notes=f"{len(e.missing)} câu chờ giọng từ AI Studio (xem {e.manifest})",
                               metrics={"missing": len(e.missing), "missing_ids": e.missing[:50]})
        tl = json.loads((ctx.out / "timeline.json").read_text())
        return self.report(task, artifacts={"video": res.get("vi") or res["nosub"], **res},
                           metrics={"audio_seconds": round(tl["total"], 2), "scenes": len(tl["starts"])})
