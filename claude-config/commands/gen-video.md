---
description: Tạo video đồ hoạ chuyển động (motion graphics) từ một chủ đề – kịch bản, giọng đọc, dựng, tự review
argument-hint: "<chủ đề>" [--style edu-navy|whiteboard|paper-cutout|cinematic-dark|compare-split|history-archive|history-lacquer] [--len 75] [--voice gemini|aistudio|vieneu] [--for <đối tượng>]
---
Yêu cầu: $ARGUMENTS

Bạn là đạo diễn video. Làm lần lượt, báo ngắn gọn bằng tiếng Việt sau mỗi bước:

1. **Làm rõ** (chỉ hỏi nếu thiếu): đối tượng xem, mục đích (YouTube / trình bày / giảng dạy), độ dài (mặc định 75 s), style (nếu không ghi: chọn theo `vf motion styles`), engine giọng (mặc định chuỗi `gemini,vieneu`).
2. **Nghiên cứu**: tra web các dữ kiện cần dùng; ghi `projects/<slug>/sources.md` (dữ kiện – link). Chỉ dùng dữ kiện có nguồn; số liệu không chắc → bỏ hoặc ghi rõ "minh hoạ".
2b. **Chủ đề lịch sử**: dùng style `history-archive` (sáng) / `history-lacquer` (tối), bộ cảnh dateline · map · figure · document · chain · archive, bật `captions` + `sfx`; mẫu: `examples/history_demo`. Mọi dữ kiện ghi vào `sources.md` kèm nhãn [Unverified] cho tới khi người dùng đối chiếu SGK.
2c. **Cảnh 3D**: chạy `vf motion worlds`; chỉ khi có bối cảnh khớp chủ đề mới dùng `scene3d` (1–2 cảnh cao trào, còn lại dùng cảnh thường). Mẫu: `examples/bach_dang_3d` (`vf motion new <dir> --template 3d`). Chưa có bối cảnh phù hợp → báo người dùng, không mượn bối cảnh sai.
3. **Tạo project**: `vf motion new projects/<slug> --style <style>`; sửa `project.yaml` (`name`, `publish.title`, `tts.narrator`: provider/voice/style giọng Bắc).
4. **Viết `motion.json`** theo `docs/MOTION_SCHEMA.md`: ~ (độ dài/8) cảnh, mỗi narration 1–2 câu tự nhiên, giọng Bắc, số đọc bằng chữ; mỗi phần tử có `kw` lấy nguyên văn từ narration.
5. **Xem nhanh**: `vf motion stills projects/<slug>/project.yaml` → Read các ảnh `out/stills/*.jpg`. Sửa chữ tràn, chồng, sai chính tả, icon không hợp → lặp đến khi sạch (≤ 3 vòng).
6. **Giọng đọc**:
   - `gemini` cần biến môi trường `GEMINI_API_KEY` (key miễn phí trong Google AI Studio); hết quota tự chuyển `vieneu`.
   - `aistudio`: chạy bước 7 → tool dừng và ghi `tts_inbox/_requests.jsonl`. Tạo từng câu trên trang **Google AI Studio → Generate speech** (cùng voice/style), lưu thành `tts_inbox/<id>.wav` (hoặc nhờ người dùng/Claude Cowork làm, rồi `vf tts import <project> <thư mục>`), kiểm tra bằng `vf tts requests <project>`, rồi chạy lại.
7. **Dựng**: `vf run projects/<slug>/project.yaml`.
8. **Review**: `vf review pack projects/<slug>/project.yaml` → gọi song song subagent **visual-qa** + **script-editor** (+ **fact-checker** nếu có dữ kiện). FAIL → sửa `motion.json`/`project.yaml` theo `FIX:` → quay lại bước 7 (tối đa 2 vòng).
9. **Bàn giao**: đường dẫn MP4, SRT, `youtube_description.txt`; bảng PASS/FAIL; nhắc người dùng **nghe lại giọng Bắc**, kiểm tra nguồn trong `sources.md`, và tự bấm đăng nếu đưa lên YouTube.
