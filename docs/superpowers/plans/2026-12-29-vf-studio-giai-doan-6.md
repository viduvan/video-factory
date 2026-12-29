# VF Studio giai đoạn 6: hoàn thiện

**Mục tiêu:** người dùng tự mở, tự làm một truyện và một phim tư liệu ngắn mà không cần hỏi.
**Spec:** `docs/superpowers/specs/2026-12-28-vf-studio-ui-design.md` mục 8.

## Quyết định
| Việc | Chọn | Lý do |
|---|---|---|
| Biểu tượng | File `.desktop` mở kèm cửa sổ terminal | Thấy được lỗi, đóng cửa sổ là tắt; không để máy chủ chạy ngầm |
| Bấm biểu tượng lần hai | Mở trang đang chạy | Không báo lỗi trùng cổng |
| Cổng bị chương trình khác dùng | Tự thử 9 cổng kế tiếp | Người dùng không phải gõ lệnh |
| Hướng dẫn | Trang trong giao diện, có test so tên nút | Không bị lệch khi đổi tên nút |
| File nguồn bị mất | Chọn lại file ngay ở nguồn đó, giữ các cảnh | Gặp thật khi chuyển phim HCM202 ngày 28/12/2026 |

## Các phần
- [x] Biểu tượng: `vf/ui/shortcut.py`, `scripts/mo_vf_studio.sh`; tìm bản đang chạy: `vf/ui/find.py`; test `tests/test_shortcut.py`
- [x] Hướng dẫn: `vf/ui/static/help.js`
- [x] Sửa lỗi khi dùng thật: chọn lại file nguồn, tìm lại file khi chuyển phim cũ, báo khi giọng đã bị xoá
- [x] `README.md`, `CLAUDE.md`
- [ ] Người dùng tự làm một truyện và một phim tư liệu ngắn, từ đầu tới MP4
