# Kịch bản lịch sử

## Dàn ý cho 5 phút
| Phần | Thời lượng | Việc cần làm |
|---|---|---|
| Mở như phim | 0:00–0:20 | Một cảnh cụ thể: ngày, nơi, một người đang làm một việc. Kết bằng một nghịch lý |
| Câu hỏi | 0:20–0:40 | Người xem sẽ hiểu được điều gì khi xem hết |
| Bối cảnh | 0:40–1:30 | Vì sao chuyện này có thể xảy ra lúc đó |
| Diễn biến | 1:30–3:15 | 2–3 chặng tăng dần, mỗi chặng có ngày và nơi |
| Bước ngoặt | 3:15–4:00 | Rơi vào khoảng 60–70 % phim |
| Hệ quả | 4:00–4:35 | Cái gì mất, cái gì còn lại |
| Hôm nay | 4:35–5:00 | Nối với người xem, quay về hình ảnh mở đầu |

## Cách viết
- Câu 6–14 tiếng, mỗi câu một ý. Văn nói, tránh từ Hán Việt nặng.
- Giải thích cơ chế bằng một vật quen thuộc.
- Mỗi 60–90 giây có một câu kéo người xem lại: "Nhưng đây mới là chỗ lạ."
- Số lớn đi kèm một phép so sánh có thể kiểm tra được.
- Không kể lại thứ đã hiện rõ trên hình.
- Một hình ảnh nhỏ lặp lại 2–3 lần giúp phim liền mạch.

## Định dạng `script.txt`
Mỗi dòng một đoạn. Dòng bắt đầu bằng `# ` là ghi chú chương, không đọc. Số và năm được `vf` đổi sang chữ khi đọc, phụ đề giữ nguyên.

## Độ dài
Đo trên bản mẫu với giọng VieNeu "Thiện Minh": khoảng 205 tiếng/phút tính cả quãng nghỉ (một mẫu 31 giây, 106 tiếng). Phim 5 phút cần khoảng 1.000 tiếng. Muốn chậm hơn thì tăng `audio.pause_sentence` và `audio.pause_paragraph` trong `project.yaml`. Đổi giọng thì đo lại.

## Trung thực
- Mọi ngày, tên, con số, quan hệ nhân quả đều phải có dòng trong `sources.md`.
- Nguồn không thống nhất → nói "có tài liệu ghi…", hoặc chọn cách nói mà các nguồn đều đúng ("cuối năm 1907").
- Giai thoại phải gọi là giai thoại. Không gán cảm xúc, ý nghĩ cho người thật như sự kiện.
- Tiêu đề ≤ 100 ký tự và đúng với nội dung phim.
