---
name: phim-su-2d
description: Làm phim hoạt hình nhân vật 2D tiếng Việt 16:9 dài 1–10 phút kể chuyện lịch sử (nhân vật mặc trang phục Việt Nam, bối cảnh Hà Nội xưa, bản đồ thật, giọng Bắc local). Dùng khi người dùng muốn video hoạt hình lịch sử có nhân vật cử động, "như phim ĐKNT", hoặc gọi /phim-su-2d.
argument-hint: "<chủ đề lịch sử>" [--len 5] [--voice vieneu|gemini|aistudio]
---
# Phim lịch sử 2D

Claude viết kịch bản và `story.json`; engine `third_party/2d-long-form/` vẽ nhân vật; `vf` lo giọng, nhạc, phụ đề. Trả lời bằng tiếng Việt.

## Quy trình
1. **Nghiên cứu.** Tra web, mở bài gốc, ghi `sources.md`: dữ kiện – link – trạng thái. Hai nguồn lệch nhau → ghi cả hai. Dữ kiện chưa mở được bài gốc → `[Unverified]`.
2. **Người dùng duyệt dữ kiện và dàn ý** trước khi viết kịch bản. Đây là điểm dừng bắt buộc.
3. **Kịch bản:** `vf puppet new projects/<slug>`, rồi viết `script.txt` theo [kich-ban-lich-su.md](references/kich-ban-lich-su.md). Gọi subagent `fact-checker`.
4. **Phân cảnh:** `vf puppet check <project.yaml>` để lấy số câu, rồi viết `story.json` theo [canh-va-nhan-vat.md](references/canh-va-nhan-vat.md). Chạy lại `check` đến khi hết cảnh báo.
5. **Xem trước:** `vf puppet stills <project.yaml> --fracs 0.4,0.9` → Read các ảnh. Sửa chữ tràn, chữ đè mặt, thẻ tên che người. Chưa tốn giọng đọc.
6. **Dựng:** `vf run <project.yaml>`. Cảnh không đổi được lấy từ cache.
7. **Chấm:** `vf review pack <project.yaml>` → đọc `out/review/REVIEW.md` và contact sheet. Cần -16 ± 1,5 LUFS, true peak ≤ -1 dBFS, độ khớp giọng ≥ 0,85.
8. **Bàn giao:** MP4, SRT, mô tả, bảng dữ kiện còn `[Unverified]`. Nhắc người dùng nghe lại giọng Bắc. Không tự duyệt, không đăng.

## Giới hạn phải tôn trọng
- Nhân vật có thật là hình minh hoạ kèm thẻ tên, không vẽ giống chân dung.
- Lời thoại không có nguồn không được trình bày như câu nói thật. Để người dẫn kể, hoặc gọi là "diễn giả", "học trò".
- Bản đồ chạm Việt Nam tự có QĐ. Hoàng Sa và QĐ. Trường Sa. Không tắt, không vẽ biên giới.
- Không sửa file trong `third_party/2d-long-form/`; phần Việt Nam nằm ở `vf/puppet/vn.py`.
