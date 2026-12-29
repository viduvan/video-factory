"""Đổi vài giá trị trong file YAML mà giữ nguyên ghi chú, thứ tự và cách trình bày của người viết."""
from __future__ import annotations
import json
import yaml


def _dump(v) -> str:
    return json.dumps(v, ensure_ascii=False)                      # JSON là YAML hợp lệ


def put(text: str, path: list[str], value) -> str:
    node = yaml.compose(text)
    if not isinstance(node, yaml.MappingNode):
        raise ValueError("File cấu hình phải có dạng tên: giá trị")
    for i, k in enumerate(path):
        hit = next((v for n, v in node.value if n.value == k), None)
        if hit is not None and i < len(path) - 1 and isinstance(hit, yaml.MappingNode):
            node = hit; continue
        for p in reversed(path[i + 1:]):
            value = {p: value}
        if hit is None:                                           # chưa có khoá: thêm vào đầu nhóm
            a = node.start_mark.index
            if node.flow_style:
                return f"{text[:a + 1]}{k}: {_dump(value)}{', ' if node.value else ''}{text[a + 1:]}"
            return f"{text[:a]}{k}: {_dump(value)}\n{' ' * node.start_mark.column}{text[a:]}"
        a, b = hit.start_mark.index, hit.end_mark.index
        old = text[a:b]; tail = old[len(old.rstrip()):]           # nhóm viết xuống dòng: dấu kết thúc nằm ở đầu dòng sau
        return f"{text[:a]}{'' if text[a - 1:a].isspace() else ' '}{_dump(value)}{tail}{text[b:]}"
    raise ValueError("Thiếu tên mục cần đổi")


def update(text: str, changes: dict[str, object]) -> str:
    """changes: {"tts.narrator.voice": "Riko", …}"""
    for k, v in changes.items():
        text = put(text, k.split("."), v)
        got = yaml.safe_load(text)
        for p in k.split("."):
            got = got[p]
        if got != v:
            raise ValueError(f"Không ghi được mục {k}")
    return text
