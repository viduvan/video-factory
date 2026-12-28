# VF Studio giai đoạn 3: bộ dựng phim tư liệu – Implementation Plan

**Goal:** dựng phim tư liệu từ dữ liệu (`loi.json` + `phim.json` + giọng đã thu), thay cho `dung.py`/`kich_hinh.py` viết riêng từng phim.
**Architecture:** `vf/footage/`: `phim.py` (đọc, kiểm `phim.json`), `moc.py` (mốc giờ, hàm thuần), `chu.py` (ASS, SRT), `tieng.py` (trộn), `hinh.py` (cắt cảnh, có cache), `dung.py` (xuất), `nhap.py` (nạp phim cũ). `vf/release.py`: phiên bản xuất dùng chung với truyện.
**Spec:** `docs/superpowers/specs/2026-12-28-vf-studio-ui-design.md` mục 5.3, 6, 7, giai đoạn 3.

## Global Constraints
- Không ghi gì vào `projects/hcm202_*` và `projects/vnr202_*`, kể cả `__pycache__`.
- Mốc của 84 mục lời và 102 cảnh lệch không quá 1 khung so với `tam/moc.json` của HCM202.
- Vị trí đổi cảnh, chữ, mốc ngày lưu theo cụm từ. Cụm từ mất thì báo lỗi ở câu đó, không làm hỏng cả phim.
- -16 ± 1,5 LUFS; true peak ≤ -1 dBFS; không lặng > 3 giây; phụ đề không chồng; mỗi nguồn hình phải có dòng nguồn hoặc đánh dấu không ghi.

## phim.json
`nhip` (tốc độ, khoảng nghỉ) · `nguon` {khoá: {file, cat "w:h:x:y", ghi | khong_ghi, y_moc, diem_cat}} · `canh` {câu | KET: [{tu, lan, nguon, giay [..], toc, mo, san}]} ·
`goc` {câu: {nguon, tu, dai, phu_de [[a,b,chữ]], hinh, tieng}} · `chuong` {số: {ten, hien, phai}} · `nhac` {số: {file, tu}} · `moc` [{cau, tu, ngay, dia, chu, het}] ·
`chu_lon` [{cau, tu, to, nho}] · `chu` [{cau, tu, chu, x, y, co, het}] · `hieu_ung` [{cau, tu, file, lech}] · `nghi_them` {câu: giây} · `ket` giây.

## Việc
- [x] 1. `phim.py`, `moc.py`, `nhap.py`; so mốc với HCM202 (và VNR202)
- [x] 2. `chu.py`: so từng dòng ASS và SRT với bản chốt HCM202
- [x] 3. `tieng.py`: so với `tam/tieng.wav`
- [x] 4. `hinh.py`, `dung.py`, `release.py`; xem thử 540p, một chương, bản đầy đủ
- [x] 5. `vf run` với `type: footage`; `vf footage nhap|moc`; test; dựng thật từ bản nạp HCM202

## Review Focus
1. Nguồn hình bị mất: dùng cảnh cắt sẵn nếu có, không thì nêu tên file thiếu.
2. Nguồn ngắn hơn cảnh: báo cảnh nào thiếu mấy giây, khung cuối được giữ chứ không lệch tiếng.
3. Sửa lời làm mất cụm từ: cảnh trước kéo dài, có báo lỗi.
4. Hai mốc quá sát: cảnh dài 0 khung bị bỏ, có báo.
5. Chữ người dùng có `{}` hoặc xuống dòng: không phá lệnh ASS.
