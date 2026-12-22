"""Task plans (who does what, with which acceptance criteria). Edit thresholds here, not in agents."""
from __future__ import annotations
from .base import Criterion as C, Task
from . import story_agents, docu_agents  # noqa: F401  (register agents)

m = lambda key: (lambda r, ctx: r.metrics.get(key))   # noqa: E731


def story_plan(proj) -> list[Task]:
    use_cast = bool(proj.story.cast_with_llm and proj.tts.cast)
    t = [
        Task("ingest", "ingest", "Tách truyện thành chương/đoạn/câu",
             criteria=[C("has_lines", "Có ít nhất 1 câu", check=lambda r, c: r.metrics["lines"] > 0),
                       C("chunk_len", "Không câu nào dài quá chunk_chars",
                         check=lambda r, c: r.metrics["max_len"] <= c.proj.story.chunk_chars)]),
        Task("text_prep", "text_prep", "Chuẩn hoá số/viết tắt để máy đọc đúng", depends_on=["ingest"],
             inputs={"pron": proj.story.pron},
             criteria=[C("no_digits", "Không còn chữ số trong văn bản đọc", check=lambda r, c: r.metrics["digits_left"] == 0)]),
    ]
    prev = "text_prep"
    if use_cast:
        t.append(Task("casting", "casting", "Gán vai và cảm xúc cho từng câu", depends_on=[prev],
                      criteria=[C("valid_roles", "Mọi vai đều nằm trong danh sách cast", check=lambda r, c: r.metrics.get("invalid", 0) == 0),
                                C("coverage", "≥ 95% câu được gán vai",
                                  check=lambda r, c: r.metrics.get("assigned", 0) >= 0.95 * max(1, r.metrics.get("total", 1))),
                                C("consistency", "Vai nhất quán: lời trong ngoặc kép gán đúng nhân vật, lời kể là narrator",
                                  judge="reviewer")]))
        prev = "casting"
    t += [
        Task("voice", "voice", "Đọc toàn bộ câu bằng giọng đã chọn", depends_on=[prev], max_attempts=4,
             criteria=[C("rendered", "Đã đọc đủ mọi câu", check=lambda r, c: r.metrics["lines"] == len(c.state["lines"]))]),
        Task("voice_qc", "voice_qc", "Nghe kiểm tra giọng đọc", depends_on=["voice"], max_attempts=5,
             inputs={"asr": True, "asr_sample": 0.1},
             criteria=[C("bad_ratio", "Tỉ lệ câu lỗi ≤ 2% (đọc lại các câu lỗi)", rework="voice",
                         check=lambda r, c: r.metrics["bad_ratio"] <= 0.02)]),
        Task("music", "music", "Chuẩn bị nhạc nền", depends_on=["voice_qc"],
             criteria=[C("has_music", "Có nhạc nền đủ độ dài (khi bật nhạc)", check=lambda r, c: r.metrics["has_music"] or not r.metrics["required"])]),
    ]
    edit_deps = ["music"]
    if proj.story.image_engine != "none":
        t.append(Task("illustrate", "illustrator", "Vẽ ảnh minh hoạ cho từng chương", depends_on=["voice_qc"],
                      criteria=[C("all_images", "Mỗi chương có 1 ảnh", check=lambda r, c: r.metrics["images"] == r.metrics["chapters"]),
                                C("fit", "Prompt khớp nội dung chương, không chữ/logo/người nổi tiếng", judge="reviewer")]))
        edit_deps.append("illustrate")
    t += [
        Task("edit", "editor", "Dựng video hoàn chỉnh", depends_on=edit_deps, max_attempts=3),
        Task("video_qc", "video_qc", "Kiểm tra bản xuất", depends_on=["edit"], max_attempts=4, inputs={"from": "edit"},
             criteria=[C("loudness", "Âm lượng tích hợp trong -16 ± 1.5 LUFS", rework="edit",
                         check=lambda r, c: r.metrics["loud_I"] is not None and abs(r.metrics["loud_I"] + 16) <= 1.5),
                       C("peak", "True peak ≤ -1 dBFS", rework="edit",
                         check=lambda r, c: r.metrics["loud_TP"] is None or r.metrics["loud_TP"] <= -0.5),
                       C("silence", "Không có khoảng lặng > 4 giây", rework="voice",
                         check=lambda r, c: r.metrics["max_silence"] <= 4.0),
                       C("duration", "Độ dài video khớp audio (±1s)", rework="edit",
                         check=lambda r, c: r.metrics["duration_gap"] <= 1.0),
                       C("subs", "Phụ đề không chồng nhau", rework="edit", check=lambda r, c: r.metrics["sub_overlaps"] == 0)]),
        Task("publish", "publisher", "Viết tiêu đề/mô tả/thẻ/chương YouTube", depends_on=["video_qc"],
             criteria=[C("title_len", "Tiêu đề ≤ 100 ký tự", check=lambda r, c: r.metrics["title_len"] <= 100),
                       C("tags_len", "Thẻ ≤ 500 ký tự", check=lambda r, c: r.metrics["tags_len"] <= 500),
                       C("honest", "Tiêu đề/mô tả không bịa nội dung không có trong truyện, tiếng Việt tự nhiên", judge="reviewer"),
                       C("approve", "Người dùng duyệt bản cuối trước khi đăng", judge="human")]),
    ]
    return t


def docu_plan(proj, topic: str = "", sources: list[str] | None = None, scenes: int = 30) -> list[Task]:
    return [
        Task("research", "research", "Tổng hợp factsheet có nguồn", inputs={"topic": topic, "sources": sources or []},
             criteria=[C("enough", "≥ 8 dữ kiện", check=lambda r, c: r.metrics["facts"] >= 8),
                       C("sourced", "Mọi dữ kiện có nguồn", check=lambda r, c: r.metrics["unsourced"] == 0),
                       C("faithful", "Dữ kiện khớp trích dẫn, không suy diễn quá tài liệu", judge="reviewer"),
                       C("approve_facts", "Người dùng duyệt độ chính xác lịch sử", judge="human")]),
        Task("script", "script", "Viết kịch bản phân cảnh", depends_on=["research"], inputs={"scenes": scenes},
             criteria=[C("length", "Tổng 3–6 phút", check=lambda r, c: 180 <= r.metrics["est_seconds"] <= 360),
                       C("only_facts", "Chỉ dùng dữ kiện trong factsheet; mốc thời gian đúng", judge="reviewer"),
                       C("northern", "Thoại tự nhiên, từ ngữ miền Bắc, hợp bối cảnh lịch sử", judge="reviewer"),
                       C("approve_script", "Người dùng duyệt kịch bản", judge="human")]),
        Task("translate", "translate", "Dịch phụ đề tiếng Anh", depends_on=["script"],
             criteria=[C("complete", "Không còn câu chưa dịch", check=lambda r, c: r.metrics["missing"] == 0),
                       C("accurate", "Dịch đúng nghĩa, giữ tên riêng tiếng Việt", judge="reviewer")]),
        Task("clips", "clips", "Xuất prompt Veo và chờ đủ clip", depends_on=["translate"], max_attempts=50,
             criteria=[C("clips_ok", "Đã xem và chọn clip đạt (đúng giọng, không chữ lạ, không logo)", judge="human")]),
        Task("edit", "docu_editor", "Dựng phim", depends_on=["clips"]),
        Task("video_qc", "video_qc", "Kiểm tra bản xuất", depends_on=["edit"], inputs={"from": "edit"},
             criteria=[C("loudness", "Âm lượng -16 ± 1.5 LUFS", rework="edit",
                         check=lambda r, c: r.metrics["loud_I"] is not None and abs(r.metrics["loud_I"] + 16) <= 1.5),
                       C("silence", "Không lặng > 3 giây", rework="edit", check=lambda r, c: r.metrics["max_silence"] <= 3.0),
                       C("approve_cut", "Người dùng xem bản dựng", judge="human")]),
    ]
