---
description: Chạy dây chuyền video-factory cho một project, review bằng các subagent và duyệt/trả về cho tới khi đạt
argument-hint: <đường dẫn project.yaml> [--max-rounds N]
---
Project: $ARGUMENTS  (mặc định tối đa 3 vòng review nếu không ghi --max-rounds)

Làm theo đúng thứ tự, báo ngắn gọn bằng tiếng Việt sau mỗi bước:

1. `vf agents run <project.yaml>`. Nếu có task `failed`: đọc `out/agent_log.jsonl` (các dòng reject/give_up), tóm tắt nguyên nhân, đề xuất cách xử lý và **dừng để hỏi người dùng**.
2. `vf review status <project.yaml>`. Nếu không có cổng chờ duyệt và mọi task `done` → sang bước 6.
3. `vf review pack <project.yaml>`, đọc `out/review/REVIEW.md`.
4. Gọi song song các subagent phù hợp với task đang chờ duyệt:
   - `research`/`script`/`translate` (phim) → **fact-checker** + **script-editor**
   - `clips` → **visual-qa** (soát prompt + clip có trong `clips/` nếu đã dựng thử)
   - `video_qc`/bản cuối → **visual-qa** + **script-editor**; truyện nghe thêm **publish-editor** ở task `publish`
   - `publish` → **publish-editor** (+ fact-checker nếu là phim lịch sử)
5. Tổng hợp kết quả:
   - Tất cả PASS → `vf agents approve <project.yaml> --note "Claude review: PASS – <tóm tắt 1 dòng>"` rồi quay lại bước 1.
   - Có FAIL → gộp các dòng `FIX:` thành **một** ghi chú cụ thể → `vf agents reject <project.yaml> --note "<ghi chú>"` rồi quay lại bước 1.
   - Riêng cổng duyệt **bản cuối trước khi đăng** (`approve` của task publish/video_qc) và cổng **clip Flow**: KHÔNG tự approve – trình bày kết quả review và hỏi người dùng.
   - Quá số vòng tối đa mà vẫn FAIL → dừng, báo cáo các lỗi còn lại.
6. Báo cáo cuối: file video, phụ đề, metadata trong `out/`; bảng PASS/FAIL theo từng subagent; những việc người dùng phải tự làm (nghe lại giọng Bắc, chọn nhãn AI khi upload, bấm đăng).
