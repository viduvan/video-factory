# HANDOFF – Tiếp tục công việc Video Factory & video ĐKNT 1907 trên công cụ AI khác
Cập nhật: 17/12/2026 · Người dùng: Phạm Văn Việt (FPT University) · Nguồn: phiên Claude (Cowork), project "VietPV6"

> **Dành cho AI tiếp nhận:** đọc hết file này trước khi làm. Trả lời người dùng **bằng tiếng Việt**, ngắn gọn, ưu tiên code/kết quả.
> Áp dụng "reality filter": nội dung chưa kiểm chứng phải gắn nhãn **[Unverified]** / suy luận gắn **[Inference]**; không trình bày suy đoán như sự thật.

---

## 1. Bối cảnh & mục tiêu
Người dùng làm video cho kênh YouTube **ChimSe (@kentv2194)**: video lịch sử/giáo dục và truyện nghe. Muốn một **công cụ sản xuất video end-to-end, miễn phí, chạy local**, có nhiều agent chuyên trách + 1 điều phối viên (orchestrator) biết bắt làm lại, và dùng Claude Code (hoặc AI khác) làm "tổng đạo diễn" để review bản cuối.

Phần cứng: laptop **NVIDIA RTX A5000 Laptop 16 GB VRAM, 32 GB RAM**, Linux. Repo trên máy: `~/Desktop/video-factory` (git, nhánh chính, **chưa push** lên remote).

## 2. Các dự án trong phiên này

### 2.1 Video "Đông Kinh Nghĩa Thục 1907" (ĐÃ XONG)
- Phim ~4–5 phút cho giáo viên THPT (lớp 10–12), clip tạo bằng Google Flow / Veo 3.1 Fast, kịch bản gốc `~/Desktop/kb video/KB VIDEO.docx`.
- Đã làm v1 → v9: lồng tiếng giọng Bắc, chuyển cảnh, nhạc nền, phụ đề VI/EN, watermark ChimSe, tải lên YouTube: https://youtu.be/-85T9jPE-pU (Riêng tư, đã có phụ đề EN). Phần còn lại người dùng tự làm.
- Chi tiết kỹ thuật & bài học: `docs/DKNT_VIDEO_TRACKER.md`.

### 2.2 Video EPU "Quản trị Khách sạn" (ĐÃ XONG, bỏ qua)
Motion graphics 77 s cho Trường ĐH Điện lực → `~/Downloads/EPU_Quan_tri_Khach_san_gioi_thieu.mp4` + `.srt`. Người dùng nói **bỏ qua chủ đề này**.

### 2.3 Video Factory (ĐANG LÀM – trọng tâm)
Kế hoạch: `docs/VIDEO_FACTORY_PLAN.md`; chốt engine local: `docs/VIDEO_FACTORY_ENGINES_LOCAL.md`; nghiên cứu Trạm AI + lộ trình: `docs/VIDEO_FACTORY_TRAMAI_INSIGHTS.md`.

Lịch sử commit (repo trong `video-factory.bundle` / `video-factory_src.zip`):
```
cb02f04 feat(motion): history template – history-archive/lacquer, 6 cảnh lịch sử, captions từng từ, SFX, font OFL, bờ biển Natural Earth, `vf motion new --template history`
65a1a92 feat: /gen-video motion engine (5 styles, 11 scene types) + multi-engine voice (gemini/aistudio inbox/vieneu), trạng thái chờ việc bên ngoài
79298a3 chore: ship Claude Code config trong claude-config/ + script cài
4b10f69 feat(review): Claude Code director scaffold – CLAUDE.md, 4 subagent review, /review-run, vf review pack
89ffeff feat: ACE-Step music + FLUX illustrator agents, docu agents e2e, setup & bench scripts
85cf41e feat(agents): orchestrator + agent chuyên trách, VieNeu TTS, Ollama/Qwen3 LLM, chuẩn hoá văn bản VN
40a2e94 feat: video-factory P0 (core, story, docu pipelines, tests)
```

## 3. Kiến trúc repo (tóm tắt)
- `vf/config.py` – schema `project.yaml` (type: story | docu | motion; tts, music, brand, publish, motion…).
- `vf/core/` – `tts/` (chuỗi provider dự phòng: `gemini`, `aistudio` inbox, `vieneu`, `edge`, `dummy`; ngoại lệ `RateLimited`, `NeedsInbox`), `audio.py` (ducking, loudnorm -16 LUFS), `gen.py` (ACE-Step nhạc, FLUX ảnh, `MOOD_PROMPTS` có `history`), `llm.py` (Ollama/Qwen3), `gpu.py` (mỗi lúc 1 model trong VRAM), `subs.py`, `video/render.py`, `cache.py` (cache theo hash nội dung).
- `vf/agents/` – `orchestrator.py` (DAG, tiêu chí auto / reviewer LLM / human; reject chuyển việc làm lại về task thượng nguồn kèm `rework_evidence`; `Report.wait` → trạng thái `waiting_human` không tốn lượt), `story_agents.py`, `docu_agents.py`, `teams.py`, `reviewer.py`.
- `vf/review.py` – gói bằng chứng review (contact sheet, ebur128, silencedetect, ASR).
- `vf/motion/` – engine `/gen-video`: `runtime.html` (dựng cảnh bằng JS, đồng hồ được bước từng khung), `pipeline.py` (timeline theo độ dài giọng, thời điểm hiện phần tử theo từ khoá `kw`, render Playwright → JPEG → ffmpeg từng khúc 300 khung, mix giọng + SFX + nhạc, SRT, metadata), `schema.py`, `sfx.py`, `styles/*.css|.md`, `fonts/` (Lora, Source Sans 3 – OFL), `geo/` (bờ biển Natural Earth rút gọn).
- `claude-config/` – CLAUDE agents/commands (`/review-run`, `/gen-video`); người dùng cài bằng `scripts/install_claude_config.sh` (copy vào `.claude/`).
- `CLAUDE.md` – vai trò "tổng đạo diễn" + tiêu chuẩn chấm của kênh (dùng được làm system prompt cho AI khác).
- `docs/MOTION_SCHEMA.md` – định dạng `motion.json` và mọi loại cảnh.
- `examples/` – `story_demo`, `docu_demo`, `motion_demo` (EPU), `history_demo` (ĐKNT 1907).
- Tests: `pytest -q` → 25 test (lần chạy gần nhất: 24 đạt + 1 lỗi đã sửa và chạy lại đạt).

### /gen-video hiện có
- 7 style: `edu-navy`, `whiteboard`, `paper-cutout`, `cinematic-dark`, `compare-split`, `history-archive` (sáng), `history-lacquer` (tối).
- 17 loại cảnh: hook, title, cards, rings, timeline, stairs, hub, chart, compare, quote, closing + **dateline, map, figure, document, chain, archive**.
- Cấp kịch bản: `"captions": true` (phụ đề hiện từng từ), `"sfx": true` (âm thanh tạo bằng thuật toán).
- Lệnh: `vf motion styles` · `vf motion new <dir> --template general|history --style …` · `vf motion stills <project.yaml>` (xem nhanh) · `vf run <project.yaml>` (render đủ).

## 4. Quyết định của người dùng (giữ nguyên)
1. Ưu tiên **miễn phí, local**: VieNeu-TTS (đã xác nhận giọng Bắc tự nhiên), Qwen3-14B qua Ollama (tiếng Việt tốt hơn), ACE-Step, FLUX, faster-whisper.
2. Bước giọng đọc **không chỉ VieNeu**: có thể dùng Google AI Studio như trước (provider `aistudio`: tool ghi `tts_inbox/_requests.jsonl`, người/AI tạo file `tts_inbox/<line_id>.wav` rồi chạy lại) hoặc Gemini API key miễn phí (`gemini`).
3. Muốn agent chuyên trách + orchestrator bắt làm lại; AI (Claude Code) điều phối và review bản cuối.
4. Học ý tưởng từ Trạm AI nhưng **không sao chép** template/prompt trả phí của họ – chỉ tự thiết kế bản riêng.

## 5. Ràng buộc bắt buộc
- Người dùng tự nhập mọi mật khẩu/API key. AI không gõ thông tin đăng nhập.
- AI **không** tự duyệt bản cuối/clip Flow, **không** đăng YouTube, **không** `git push`, **không** xoá file của người dùng.
- Phim lịch sử: chỉ dùng dữ kiện kiểm chứng được, ghi trong `sources.md`/`factsheet`; giọng đọc **giọng Bắc**.
- Bản đồ có lãnh thổ Việt Nam **bắt buộc** ghi nhãn **QĐ. Hoàng Sa** và **QĐ. Trường Sa**.
- Không dùng ảnh/chân dung người thật nổi tiếng khi không có quyền; ảnh tư liệu phải có nguồn.
- Trước khi ghi đè file trên máy: so với bản git đã đồng bộ gần nhất để không đè chỉnh sửa của người dùng.

## 6. Trạng thái & việc còn lại
**Người dùng cần tự chạy trên máy:**
1. `bash scripts/setup_local.sh` (hoặc `pip install -e . playwright google-genai && playwright install chromium`).
2. `bash scripts/install_claude_config.sh` (nếu dùng Claude Code).
3. `python scripts/bench.py` → gửi `bench_report.json` để tinh chỉnh engine.
4. Render bản lịch sử có giọng: sửa `examples/history_demo/project.yaml` → `tts.narrator.provider: "gemini,vieneu"` (hoặc `aistudio`), chạy `vf run examples/history_demo/project.yaml`.

**[Unverified] chưa kiểm chứng:** API Python của VieNeu và ACE-Step; model id Gemini TTS (mặc định trong code `gemini-3.8-flash-tts`, đổi bằng env `VF_GEMINI_TTS_MODEL`) và hạn mức miễn phí; dữ kiện ĐKNT trong `examples/history_demo/sources.md` (tháng 3/1907, phố Hàng Đào, Lương Văn Can 1854–1927, 4 ban, đóng cửa cuối 1907) → đối chiếu SGK Lịch sử 11.

**Lộ trình đề xuất tiếp theo (người dùng chưa chọn):**
1. Khổ dọc 9:16 cho Shorts/TikTok.
2. Mascot ChimSe (SVG, ~5 trạng thái biểu cảm) phản ứng theo lời kể.
3. Bộ vẽ tay: bàn tay cầm bút theo nét SVG, quét lộ tranh FLUX, phụ đề viết tay.
4. Gói thể loại sáng/tối: bản tin, giáo dục (công thức KaTeX), du lịch, podcast/truyện nghe (sóng âm).
5. Camera liên tục / diorama nhiều lớp; video từ URL bài viết (có ghi nguồn).
Ghi chú: lớp nhiễu phim của style lịch sử làm file gốc rất nặng (~195 MB/95 s ở crf 18) → cân nhắc giảm cường độ hoặc tăng crf.

## 7. Bài học kỹ thuật quan trọng
- Tải file từ AI Studio hay bị cắt cụt → đợi `src` audio ổn định và kích thước > 30 KB rồi mới tải.
- Video ngắn hơn audio → lấy `duration(voice)`, lặp nền +2 s, mux với `-t` theo audio.
- Chữ tiêu đề tràn sang cảnh sau → `clamp_to_scenes` (chữ gắn với cảnh).
- Chờ clip bên ngoài làm cạn lượt thử → `Report.wait`.
- Render motion: bước đồng hồ trang (`draw(t)`), chụp JPEG q92, pipe vào ffmpeg từng khúc, đặt tên tạm `.tmp.mp4` rồi đổi tên khi ffmpeg exit 0; concat `-c copy`, mux `-c:v copy`.
- Veo nói tiếng Việt: đặt "Spoken language: Vietnamese only…" ở ĐẦU prompt + câu thoại cụ thể + "no English words at all".

## 8. Cách tiếp tục trên AI khác
1. Giải nén `video-factory_src.zip` (hoặc `git clone video-factory.bundle video-factory` để có cả lịch sử commit). Repo trên máy người dùng `~/Desktop/video-factory` là bản chính, đã đồng bộ tới commit `cb02f04`.
2. Cho AI đọc: file này → `CLAUDE.md` → `docs/MOTION_SCHEMA.md` → các file trong `docs/` của gói này.
3. Dán `PROMPT_TIEP_TUC.md` làm tin nhắn đầu tiên.
