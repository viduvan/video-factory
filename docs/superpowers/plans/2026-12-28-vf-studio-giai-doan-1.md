# VF Studio giai đoạn 1: khung UI + phòng thu giọng – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** `vf ui` mở trang web trên máy, thu/nghe/chọn/thu lại giọng clone cho phim tư liệu và truyện audio.

**Architecture:** `vf/voice` giữ mọi logic giọng, không biết gì về web. `vf/ui` là FastAPI + hàng đợi một việc một lúc; việc GPU chạy trong một tiến trình con giữ model, nhận/trả JSON từng dòng. File trong thư mục phim là nguồn dữ liệu duy nhất.

**Tech Stack:** Python 3.12, FastAPI, uvicorn, VieNeu v3 Turbo, faster-whisper, HTML/CSS/JS thuần.

**Spec:** `docs/superpowers/specs/2026-12-28-vf-studio-ui-design.md`

## Global Constraints
- Chỉ nghe `127.0.0.1`, cổng mặc định 8787. Kiểm `Host`, `Origin`; lệnh ghi phải có header `X-VF: 1`.
- Chỉ đọc/ghi trong `projects/`. Ghi qua file tạm rồi đổi tên; giữ 20 bản cũ; file đã đổi từ khi mở → HTTP 409.
- Phim đã chốt (`*ban_chot*.mp4` hoặc `studio.json` có `chot: true`) → HTTP 423 với mọi lệnh ghi.
- Không xoá lượt thu. Không tự thay lượt người dùng đã chọn hoặc đã xác nhận nghe, khi lời chưa đổi.
- Khớp lời đạt: ≥ 0,85. Phim tư liệu thu 2–3 lượt mỗi câu; truyện thu 1 lượt, thêm tối đa 2 khi < 0,85.
- Phim tư liệu chỉ một giọng người dẫn; truyện có giọng theo vai.
- Kho giọng: mẫu 3–8 giây, bắt buộc tên chủ giọng và xác nhận đồng ý.
- `giong/cau/<id>.wav|json` giữ định dạng của `thu_loi.py`.
- Test không cần GPU (`VF_VOICE_ENGINE=dummy`). Chưa commit khi người dùng chưa yêu cầu.

## Review Focus
1. Lời rỗng hoặc chỉ có dấu câu → câu báo lỗi riêng, cả hàng đợi không dừng. (Việc 2)
2. Truyện chèn đoạn vào giữa → các câu khác giữ mã và giọng. (Việc 2)
3. Dừng việc khi đang ghi một câu → lượt cũ còn nguyên, không có file dở. (Việc 3)
4. Tên thư mục/đường dẫn kiểu `../`, liên kết ra ngoài `projects/` → bị từ chối. (Việc 4)
5. UI mở sẵn, Claude Code sửa `loi.json` → báo xung đột, không ghi đè. (Việc 4)

## File
| File | Trách nhiệm |
|---|---|
| `vf/voice/reading.py` | Chữ → chữ để đọc; chấm khớp lời |
| `vf/voice/files.py` | Ghi an toàn, bản cũ, dấu phiên bản file, khoá |
| `vf/voice/store.py` | Một phim: danh sách câu, lượt thu, lựa chọn, cấu hình giọng |
| `vf/voice/engine.py` | VieNeu + Whisper, và engine giả để test |
| `vf/voice/record.py` | Thu một câu nhiều lượt, chọn lượt tốt nhất |
| `vf/voice/library.py` | Kho giọng `projects/_giong/` |
| `vf/ui/worker.py`, `vf/ui/jobs.py` | Tiến trình GPU; hàng đợi |
| `vf/ui/server.py`, `vf/ui/static/*` | API và trang web |

---

### Task 1: Đọc số và chấm khớp lời
**Files:** Create `vf/voice/reading.py`; Test `tests/test_voice.py`
**Produces:** `to_spoken(text, pron: dict|None) -> str`, `score(script, heard, pron) -> float`, `word_count(text) -> int`

- [x] Test: `to_spoken("1.250.000 đồng")=="một triệu hai trăm năm mươi nghìn đồng"`; `"22,32"→"hai mươi hai phẩy ba mươi hai"`; `"12/3/1968"→"ngày mười hai tháng ba năm một nghìn chín trăm sáu mươi tám"`; `"86%"` có "phần trăm"; `score("Năm 1945.","năm 1945")==1`
- [x] Viết mã, chạy `pytest tests/test_voice.py -q` → đạt
- [x] So `score` với điểm đã lưu của 101 câu VNR202 và 77 câu HCM202: không câu nào đang ≥ 0,85 bị tụt xuống dưới

### Task 2: Kho dữ liệu của một phim
**Files:** Create `vf/voice/files.py`, `vf/voice/store.py`, `vf/voice/library.py`; Test `tests/test_voice.py`
**Produces:** `Store(root)` với `.kind` ("tulieu"|"truyen"), `.locked`, `.lines()`, `.view()`, `.save_lines(lines, etag)`, `.save_text(text, etag)`, `.takes(id)`, `.add_take(line, wav_src, info) -> str`, `.select(id, take, by_user)`, `.set_heard(id, ok)`, `.config()`, `.save_config(cfg)`; `Library(projects)` với `.list()`, `.add(src, start, end, name, owner, consent)`, `.resolve(ref) -> dict`

- [x] Test: giọng cũ trong `giong/cau` được lưu vào `giong/luot/<id>/` trước khi thay; sửa lời → trạng thái `cu`; phim chốt → `Locked`; etag sai → `Conflict`; chèn đoạn truyện giữ mã; mẫu giọng 2 giây hoặc thiếu đồng ý → `ValueError`
- [x] Viết mã, test đạt

### Task 3: Thu giọng và hàng đợi
**Files:** Create `vf/voice/engine.py`, `vf/voice/record.py`, `vf/ui/worker.py`, `vf/ui/jobs.py`; Test `tests/test_voice.py`, `tests/test_ui.py`
**Produces:** `record_line(store, line, engine, voice, policy) -> dict`; `Queue(projects)` với `.add(kind, project, params)`, `.stop(id)`, `.move(id, delta)`, `.list()`, `.close()`

- [x] Test: truyện dừng ở 1 lượt khi đạt, thu tới 3 lượt khi kém; không thay lượt người dùng chọn; dừng việc → trạng thái `dung`, lượt cũ còn; mở lại sau khi bị tắt → `ngat`
- [x] Viết mã, test đạt

### Task 4: API
**Files:** Create `vf/ui/server.py`; Modify `vf/cli.py` (`vf ui`), `pyproject.toml` (nhóm `ui`, package-data); Test `tests/test_ui.py`
**Produces:** `create_app(projects: Path, port: int) -> FastAPI`

- [x] Test: Host lạ → 403; thiếu `X-VF` → 403; `../` và symlink ra ngoài → 404; xung đột → 409; phim chốt → 423; tạo truyện, thu bằng engine giả, chọn lượt, nghe qua `Range`
- [x] Viết mã, test đạt

### Task 5: Giao diện
**Files:** Create `vf/ui/static/index.html`, `style.css`, `app.js`
- [x] Dự án, Kho giọng, Hàng đợi, Kịch bản, Giọng; các bước sau ghi "sắp có"
- [x] Playwright: tạo truyện → thu → nghe → chọn lượt → đánh dấu đã nghe, không lỗi console

### Task 6: Chạy thật trên máy
- [x] VNR202 hiện 101 câu; thu lại một câu bằng giọng thật trên **bản sao** của phim; dừng giữa chừng không mất lượt cũ
- [x] Toàn bộ test cũ và mới đạt; README có mục `vf ui`
