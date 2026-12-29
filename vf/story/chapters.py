"""Thêm, sửa, đổi chỗ, xoá từng chương của truyện. Chương nằm trong văn bản truyện, nên mọi thao tác đều là sửa văn bản
rồi đọc lại; câu không đổi giữ nguyên mã và lượt thu, ảnh đi theo chương của nó."""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from ..voice import files as F
from ..voice.store import Store
from . import ingest, studio

NUM = re.compile(r"^(?:Chương|Chapter|Phần)\s+(\d+)", re.I)


@dataclass
class Part:
    """Một chương đúng như split_chapters thấy, nhưng giữ nguyên chữ gốc."""
    title: str = "Mở đầu"
    head: int = -1                                       # khối nào là dòng tên chương; -1: phần mở đầu chưa có tên
    blocks: list[str] = field(default_factory=list)
    n: int = 0                                           # số đoạn văn

    @property
    def raw(self) -> str:
        return "\n\n".join(self.blocks)

    @property
    def body(self) -> str:
        if self.head < 0:
            return self.raw
        rest = self.blocks[self.head].split("\n", 1)[1:]
        return "\n\n".join(x.strip() for x in [*rest, *self.blocks[self.head + 1:]] if x.strip())


def split(text: str, regex: str) -> list[Part]:
    rx, out, cur = re.compile(regex, re.M), [], Part()
    for b in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        first, *rest = ingest.normalize(b).split("\n", 1)
        if not first:
            continue
        if rx.match(first.strip()):
            keep = [] if cur.n else cur.blocks           # tên chương không có đoạn nào không thành chương: đi kèm chương sau
            if cur.n:
                out.append(cur)
            cur = Part(first.strip(), len(keep), [*keep, b.strip()], int(bool(rest and rest[0].strip())))
        else:
            cur.blocks.append(b.strip()); cur.n += 1
    if cur.n:
        out.append(cur)
    elif cur.blocks and out:
        out[-1].blocks += cur.blocks
    return out


def heading(title: str, parts: list[Part], regex: str, old: str = "") -> str:
    """Tên chương mà máy nhận ra được: thiếu “Chương N” thì thêm vào."""
    t = " ".join(title.split())[:120]
    if t and re.match(regex, t):
        return t
    m = NUM.match(old); n = int(m[1]) if m else max([int(k[1]) for p in parts if (k := NUM.match(p.title))], default=0) + 1
    return f"Chương {n}: {t}" if t else old or f"Chương {n}"


def read(store: Store, ch: int) -> dict:
    L = _parts(store)
    return {"ten": L[ch].title if L[ch].head >= 0 else "", "text": L[ch].body} if 0 <= ch < len(L) else _none()


def _none():
    raise ValueError("Không có chương này. Hãy tải lại trang")


def _parts(store: Store) -> list[Part]:
    if store.kind != "truyen":
        raise ValueError("Chỉ truyện audio mới sửa theo chương")
    if store.text_path.suffix.lower() == ".docx":
        raise ValueError("Truyện này đọc từ file Word. Hãy sửa trong Word")
    return split(ingest.read_text(store.text_path), store.proj.story.chapter_regex)


def edit(store: Store, viec: str, etag: str, ch: int = -1, ten: str = "", text: str = "", toi: int = -1) -> dict:
    """viec: them (đặt sau chương toi; -1 là cuối truyện) | sua | doi (đưa tới vị trí toi) | xoa."""
    store._writable(); L, rx = _parts(store), store.proj.story.chapter_regex
    if F.etag(store.text_path) != etag:
        raise F.Conflict("Truyện đã được sửa ở nơi khác sau khi bạn mở. Hãy tải lại trang")
    if viec != "them" and not 0 <= ch < len(L):
        _none()
    items: list[tuple[int | None, str]] = [(i, p.raw) for i, p in enumerate(L)]              # (vị trí cũ, chữ)
    if viec in ("them", "sua"):
        old = L[ch] if viec == "sua" else None
        body, named = split(text, rx), bool(ten.strip())
        if not body:
            raise ValueError("Chương chưa có chữ nào")
        if named and body[0].head >= 0:                                                      # dán cả dòng tên chương: dùng tên ở ô Tên
            text = "\n\n".join(x for x in [body[0].body, *(p.raw for p in body[1:])] if x)
        if named or (body[0].head < 0 and not (old and ch == 0 and old.head < 0) and (old or L)):
            text = heading(ten, L, rx, old.title if old and old.head >= 0 else "") + "\n\n" + text.strip()
        if old:
            items[ch] = (ch, text)
        else:
            items.insert(len(L) if toi < 0 else min(toi + 1, len(L)), (None, text))
    elif viec == "doi":
        if not 0 <= toi < len(L):
            _none()
        if L[0].head < 0 and 0 in (ch, toi):
            raise ValueError("Phần Mở đầu chưa có tên chương nên phải đứng đầu. Bấm Sửa để đặt tên trước")
        items.insert(toi, items.pop(ch))
    elif viec == "xoa":
        items.pop(ch)
    else:
        raise ValueError("Không có thao tác này")
    before, pics = [x["id"] for x in store.lines() if x["ch"] == ch], studio.pictures(store)
    tag = store.save_text("\n\n".join(raw.strip() for _, raw in items) + "\n", etag)
    store = Store(store.root); lines = store.lines(); names = store.chapters(lines)
    at, moved, here = 0, {}, 0
    for i, raw in items:
        if i is not None:
            moved[i] = at
        if i == (ch if viec != "them" else None):
            here = at
        at += len(split(raw, rx))
    if pics["ch"]:
        now = {str(moved[int(k)]): {**v, "title": names[moved[int(k)]]} for k, v in pics["ch"].items() if int(k) in moved and moved[int(k)] in names}
        with F.lock(store.root):
            F.write_json(store.root / "hinh/canh.json", {**pics, "ch": now}, backup_in=store.root)
        if viec == "xoa" and (f := pics["ch"].get(str(ch), {}).get("file")) and f not in {v["file"] for v in now.values()}:
            (store.root / f).unlink(missing_ok=True)
    if viec == "xoa":
        store.purge(set(before) - {x["id"] for x in lines})
    return {"etag": tag, "ch": here}
