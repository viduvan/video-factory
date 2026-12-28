# VF Studio giai đoạn 2: truyện audio trọn gói – Implementation Plan

**Goal:** từ văn bản truyện tới MP4/M4A, phụ đề, mô tả YouTube, hoàn toàn trên UI.
**Architecture:** `vf/story/studio.py` dựng video từ các lượt thu đã chọn; `vf/story/assist.py` gọi Qwen3; `vf/ui/story_api.py` là API; hàng đợi thêm nhiều loại việc, mỗi loại một "làn" GPU, đổi làn thì tắt tiến trình cũ để nhả VRAM.
**Spec:** `docs/superpowers/specs/2026-12-28-vf-studio-ui-design.md` mục 5.2, 6, 7.

## Global Constraints
- Như giai đoạn 1. Thêm: mỗi lần xuất là file mới `ban_xuat/v<N>_<tên>.mp4`; bản chốt khoá cả dự án, sửa tiếp phải tạo bản sao.
- Ngưỡng: khớp lời ≥ 0,85; -16 ± 1,5 LUFS; true peak ≤ -1 dBFS; không lặng > 4 giây; phụ đề không chồng; tiêu đề ≤ 100, thẻ ≤ 500 ký tự.
- Không xuất khi còn câu chưa thu, lời đã sửa, hoặc thu bằng giọng cũ.
- Thẻ `[Vai]` trong văn bản thắng vai người dùng chọn; vai người dùng chọn thắng vai Qwen3 đoán.
- Mô tả luôn có ghi chú AI: giọng; ảnh và nhạc nếu do AI tạo.
- Cảm xúc tự do **không làm**: VieNeu v3 Turbo chỉ nhận `[cười]`, `[thở dài]`, `[hắng giọng]`; ba thẻ này được giữ khi đọc, bỏ khỏi phụ đề.

## Việc
- [x] 1. `Store`: vai theo câu, câu thu bằng giọng cũ, khoảng nghỉ; `.docx`; ba thẻ sắc thái
- [x] 2. `studio.py`: ghép giọng, nhạc nền, hình nền, ghép video, đo, phiên bản, mô tả
- [x] 3. `assist.py`: đoán vai, prompt ảnh, tiêu đề/mô tả; tự bật và tắt Ollama
- [x] 4. Hàng đợi nhiều làn, dừng cả nhóm tiến trình con
- [x] 5. API và ba màn hình: Hình & nhạc, Xuất video, Kiểm tra & đăng
- [x] 6. `vf agents run`: dùng lượt thu đã chọn; phụ đề giữ chữ số
- [x] 7. Chạy thật trên bản sao: đoán vai, ảnh, nhạc, xuất, đo

## Review Focus
1. Truyện nhiều giờ: ghép giọng và nhạc theo dòng, không nạp hết vào RAM.
2. Dừng việc giữa lúc ffmpeg/Ollama chạy: không để lại tiến trình con, không có bản xuất dở.
3. Sửa truyện làm lệch số chương: ảnh cũ không bị gắn nhầm chương.
4. Qwen3 trả JSON thiếu hoặc bịa vai: bỏ qua dòng sai, không hỏng dữ liệu.
5. Xuất từng tập: mốc chương của mỗi tập bắt đầu từ 0:00.
