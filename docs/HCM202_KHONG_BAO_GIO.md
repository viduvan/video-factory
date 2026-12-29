# HCM202 – phim "Không bao giờ": tiến độ và bàn giao

**Trạng thái (28/12/2026): đã chốt bản cuối.** Còn một việc: nghe trọn phim một lần trước khi nộp.
Phim làm cho môn HCM202, không đăng công khai.

Thư mục phim: `projects/hcm202_khong_bao_gio/`. Git bỏ qua `projects/`, nên phim, kịch bản và mã dựng **chỉ có trên máy này**.

## Sản phẩm
| File | Nội dung |
|---|---|
| `khong_bao_gio_ban_chot.mp4` | **Bản nộp**, có logo ChimSe / @kentv2194 ở góc phải dưới; 1920×1080, 24 fps, 11:11, 322 MB |
| `khong_bao_gio_ban_chot_khong_logo.mp4` | Cùng phim, không logo, 319 MB |
| `phu_de.srt` | Phụ đề tiếng Việt, 183 dòng |
| `loi.json` | Lời đọc cuối cùng, gồm cả đoạn mở đầu |
| `kich-ban-nhap.md` | Kịch bản duyệt lần đầu (10:44); chưa có đoạn mở đầu, mốc giờ đã cũ |
| `bang-nguon.md` | Nguồn từng dữ kiện, phim, ảnh và giấy phép |

## Nội dung
| Bắt đầu | Phần |
|---|---|
| 0:00 | Mở đầu dẫn dắt |
| 0:26 | 1. Một chữ |
| 1:23 | 2. Ngày độc lập, két rỗng |
| 2:27 | 3. Bữa cơm nhịn |
| 3:37 | 4. Những lá thư không hồi âm |
| 4:32 | 5. Trở về từ Pháp |
| 5:29 | 6. Cánh cửa mở |
| 6:30 | 7. Đúng mười năm sau |
| 7:54 | 8. Lời hẹn với miền Nam |
| 10:02 | 9. Cái chiêng của bạn |
| 10:58 | Bảng nguồn |

## Đã hoàn thành
- [x] Đối chiếu dữ kiện với *Hồ Chí Minh Toàn tập* (2011) và các nguồn trong `bang-nguon.md`; bỏ các chi tiết không tìm được nguồn.
- [x] Lời đọc: VieNeu-TTS nhân bản giọng người làm phim, có sự đồng ý. Chỉ người dẫn chuyện dùng giọng AI; nhân vật giữ tiếng gốc.
- [x] Hình: 67 đoạn phim tư liệu, 35 cảnh đồ hoạ hoặc ảnh thật; không có nhân vật hoạt hình.
- [x] Mốc thời gian ở góc trái trên.
- [x] Ảnh thật thay hình vẽ chiêng, két sắt, bát gạo, nhà ngập lụt; bìa Toàn tập lấy từ phim của NXB.
- [x] Bỏ ảnh tấm bằng huân chương vì không phải của Chủ tịch Hồ Chí Minh; thay bằng chữ và phim VTV4.
- [x] Làm mờ chữ trên cửa két; bỏ ghi chú ở cảnh két sắt và cảnh ngập lụt.
- [x] Nhạc nền: 6 bản tạo bằng Stable Audio trên máy.
- [x] Logo kênh, cùng kiểu với các video khác.

## Kết quả kiểm tra bản nộp
| Mục | Kết quả | Tiêu chuẩn kênh |
|---|---|---|
| Độ to | -16.0 LUFS | -16 ± 1.5 |
| Đỉnh âm thanh | -2.0 dBFS | ≤ -1 |
| Khoảng lặng | Không có đoạn nào ≥ 2,5 s | ≤ 3 s |
| Khung đen, đứng hình | Không có đoạn đen ≥ 0,4 s hay đứng hình ≥ 2 s | Không có |
| Khớp lời đọc (máy chép lại 77 câu) | Trung bình 0,995; câu thấp nhất 0,929 | ≥ 0,85 |
| Phụ đề | Không dòng nào chồng nhau | Không chồng nhau |
| Nghe lại giọng Bắc | **Chưa có xác nhận** | Người làm phim nghe |

## Điểm cần biết khi bảo vệ bài
- **Ngày phỏng vấn:** Toàn tập ghi 7/5/1964, Báo Nhân Dân ghi 5/6/1964. Phim theo Toàn tập; khác biệt này **không** được ghi trên hình, nên cần sẵn câu trả lời.
- **Chữ "Jamais":** có trong phim phỏng vấn, không có trong bản in Toàn tập.
- **Phụ đề tiếng Pháp:** bản dịch chưa có người biết tiếng Pháp duyệt.
- **1.250.000 đồng và 58 vạn tiền rách:** mới có một nguồn báo.
- **Câu "Muốn người ta giúp cho…":** lấy theo slide Session 22, chưa đọc bản gốc trong Toàn tập.
- **Bản ghi âm Tuyên ngôn Độc lập:** chưa rõ thực hiện năm nào; phim không ghi là "ghi âm 2/9/1945".
- **Ảnh minh hoạ không phải ảnh của sự kiện:** két sắt ở Mỹ; ảnh ngập lụt chụp khoảng 1915, không phải năm 1945. Hai cảnh này không có ghi chú trên hình; tác giả ảnh có trong bảng nguồn cuối phim.
- **Phim sưu tầm trên mạng:** một số đoạn chưa xác định được cơ quan lưu trữ gốc; bảng nguồn cuối phim đã ghi rõ.
- **Bản quyền:** phim tư liệu thuộc INA, VTV, Báo Nhân Dân và NXB Chính trị quốc gia Sự thật. Ảnh nạn đói của Võ An Ninh chưa kiểm tra giấy phép. Logo ChimSe chỉ là dấu của bên làm video. Cần xem lại quyền sử dụng nếu sau này muốn đăng công khai.

## Dựng lại khi cần
Bản hiện tại đã chốt; chỉ dựng lại khi có yêu cầu mới. Hãy ghép ra tên file mới để không ghi đè bản chốt.

```bash
cd projects/hcm202_khong_bao_gio
. cong_cu/moi_truong.sh
$PY cong_cu/dung.py moc              # mốc thời gian
$PY cong_cu/dung.py ve               # cảnh đồ hoạ và ảnh, khoảng 4,5 phút
$PY cong_cu/dung.py tl               # cắt phim tư liệu
$PY cong_cu/dung.py tieng            # trộn tiếng
$PY cong_cu/dung.py ghep ban_moi.mp4 # ghép, phụ đề, logo; khoảng 2–3 phút
```

Danh sách cảnh, mốc ngày và dòng ghi nguồn nằm ở `cong_cu/kich_hinh.py`; hình vẽ ở `cong_cu/ve.js`.
