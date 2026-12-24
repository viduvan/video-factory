# Quy tắc của kênh ChimSe cho bộ skill này

- **Ngôn ngữ:** chữ trên hình, giọng và phụ đề bằng tiếng Việt. Phông đã đủ dấu: dùng `kit/fonts/vi-*.woff2`. Phông không có tiền tố `vi-` thiếu dấu.
- **Giọng Bắc local:** trong thư mục clip chạy `"$KIT/.venv/bin/python" "$KIT/tts_vi.py"` (đọc `script.json`, ghi `audio/vo_vi.wav`). Không chạy `setup.sh --voice`: đó là giọng và nhận dạng tiếng Anh.
- **Mốc từ:** `"$KIT/.venv/bin/python" "$KIT/words.py" audio/vo.wav script.json` dùng Whisper tiếng Việt.
- **Dữ kiện:** mọi ngày, tên, con số phải có trong `sources.md` cạnh clip. Biểu đồ không bịa số; thiếu số thật thì ghi "minh hoạ" trên hình.
- **Bản đồ `/vox`:** nhãn QĐ. Hoàng Sa và QĐ. Trường Sa tự vẽ khi vùng đó nằm trên tờ bản đồ. Kiểm tra ảnh tĩnh để chắc rằng không bị vật khác che hay nằm ngoài khung; nếu Việt Nam hiện mà nhãn không hiện thì dời khung hoặc thêm ô phụ.
- **Cảnh dựng sẵn không dùng lại cho chủ đề khác:** `/vox` là máy bay và Tây Tạng, `/kurzgesagt` là các hành tinh. Chủ đề khác phải viết cảnh mới theo mục "Write a new scene".
- **Âm thanh:** -16 LUFS, true peak ≤ -1 dBFS.
- **Lưu clip ở** `projects/<slug>/`, không ghi vào thư mục skill.
- **Không tự đăng.** Nhắc người dùng nghe lại giọng. Mô tả ghi chú nội dung tạo bằng AI/phần mềm.
