# VF Studio giai đoạn 5: bảng điều khiển docu, motion, puppet và kho tư liệu

**Mục tiêu:** không mở terminal vẫn chạy được dự án mẫu của cả ba loại, duyệt/trả về được với docu; mọi thứ máy tạo ra nằm trong một cơ sở dữ liệu.
**Spec:** `docs/superpowers/specs/2026-12-28-vf-studio-ui-design.md` mục 5.1, 6 và 8.

## Quyết định
| Việc | Chọn | Lý do |
|---|---|---|
| Cơ sở dữ liệu | SQLite `projects/_kho/kho.db`, file để bên cạnh | Không cần cài máy chủ; file phim hàng trăm MB không hợp để trong SQLite |
| Khi nào tính là "đã có" | Chỉ khi có dòng trong cơ sở dữ liệu, ghi sau khi file trọn vẹn | Dừng giữa chừng không để lại file hỏng được dùng lại |
| `.vfcache` cũ | Nhận một lần bằng liên kết cứng, không xoá | Không tốn thêm đĩa, không đụng file của người dùng |
| Chạy việc | Gọi đúng lệnh `vf` trong tiến trình riêng | Giống hệt terminal, trả VRAM ngay khi xong |
| Sửa `project.yaml` | Thay đúng đoạn chữ của giá trị (`vf/core/yamlset.py`) | Giữ ghi chú của người viết |
| Giọng AI Studio | Nhớ file nào đã đọc lời nào | Sửa lời thì không dùng nhầm giọng đọc lời cũ |
| Bản dựng | Mỗi bản khác nhau được giữ trong `ban_xuat/` | `out/` bị ghi đè mỗi lần dựng |

## Các phần
- [x] Dòng nguồn cỡ chữ bằng phim VNR202, nền tối, không đè logo: `vf/footage/chu.py`
- [x] Kho: `vf/core/kho.py`, `vf/release.py`, test `tests/test_kho.py`
- [x] Tạo dự án từ mẫu: `vf/scaffold.py` (dòng lệnh và UI dùng chung)
- [x] Logic bảng điều khiển: `vf/panel.py`; API: `vf/ui/panel_api.py`, `vf/ui/kho_api.py`; hàng đợi: `vf/ui/worker.py`
- [x] Giao diện: `static/panel.js`, `static/kho.js`; test `tests/test_panel.py`
