# VF Studio – giai đoạn 4: phim tư liệu trên giao diện

**Mục tiêu:** làm trọn phim tư liệu bằng giao diện: gắn hình vào từng từ, tải YouTube, đồ hoạ, nhạc, chữ, xuất, kiểm tra, chốt.
**Xong khi:** nạp VNR202 vào một dự án mới và xuất trọn phim qua giao diện, đạt mọi mức đo ở mục 7 của spec.
**Spec:** `../specs/2026-12-28-vf-studio-ui-design.md` (mục 5.3, 6, 7).

## Quyết định
- `phim.json` vẫn là nguồn duy nhất. Giao diện gửi phần thay đổi kèm etag; máy chủ kiểm rồi ghi, giữ 20 bản cũ.
- Giao diện gửi vị trí chữ được bấm; máy chủ đổi thành cụm từ ngắn nhất (`moc.anchor`). Sửa lời làm mất cụm từ thì hiện "gắn lại".
- Đồ hoạ có hai dạng. (a) Nguồn `{"canh": {type, data}}`: cảnh mẫu của `vf motion`, dài đúng bằng cảnh, hiện theo giờ thật của từng từ.
  (b) `do_hoa: "<tên>"` trên một cảnh: lớp chữ trong suốt lấy từ `do_hoa/mau.js` + `mau.css` của phim, đặt trên phim thật. Phim VNR202 dùng cách này.
- Phim làm bằng script (`cong_cu/kich_hinh.py`) chuyển sang một dự án mới; thư mục cũ chỉ đọc.
- YouTube: chỉ nhận link một video, tối đa 1080p, lưu link, kênh, ngày tải. Giao diện nói rõ người dùng tự lo quyền sử dụng.
- Không có nút xoá phim, nguồn, lượt thu. Chỉ chốt bản xuất cả phim.

## Việc
- [x] 1. `vf/footage/dohoa.py`: cảnh mẫu, lớp trong suốt; `moc`, `hinh`, `dung`, `nhap` dùng chúng
- [x] 2. `vf/footage/sua.py`: xem, kiểm, ghi `phim.json`; khung hình xem trước; thông tin nguồn
- [x] 3. `vf/footage/tai.py`: tải YouTube
- [x] 4. `vf/ui/footage_api.py`, hàng đợi, tiến trình; chốt, bản sao, nội dung đăng dùng chung với truyện
- [x] 5. `film.js`: Hình, Nhạc & chữ, Xuất phim; `publish.js` dùng chung
- [x] 6. Kiểm tra tự động; đi hết luồng bằng trình duyệt
- [x] 7. Xuất trọn VNR202 qua giao diện, xem khung hình, đo
- [x] 8. README, commit từng phần vào `vf-studio`

## Dễ hỏng
- Sửa lời sau khi gắn hình · hai nơi cùng sửa `phim.json` · file nguồn bị chuyển đi · chữ có `{}` `<>` · bấm Dừng khi đang tải.
