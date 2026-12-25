# motion.json – kịch bản cho /gen-video

```json
{"title": "Tiêu đề video", "header": "NHÃN NHỎ GÓC TRÁI (tuỳ chọn)", "style": "edu-navy (tuỳ chọn)",
 "scenes": [{"type": "<loại cảnh>", "narration": "Lời đọc của cảnh (1–2 câu, ≤ 35 từ)", "data": {...}, "hold": 0}]}
```
Thời lượng mỗi cảnh = độ dài giọng đọc + 1.2 s. Video 60–90 s ≈ 8–10 cảnh. Phần tử có `kw` sẽ hiện **đúng lúc** từ khoá đó được đọc
(kw phải là cụm từ có thật trong `narration`, viết y hệt; số đọc bằng chữ thì kw cũng bằng chữ).

| type | data | Dùng khi |
|---|---|---|
| `hook` | `q`, `sub`, `icons[]` (≤ 6) | Câu hỏi mở đầu |
| `title` | `kicker`, `title` (cho phép `<br>`), `subtitle`, `chips[] {label, value, kw, size}` (≤ 2) | Giới thiệu tên chủ đề + 1–2 thông tin chính |
| `cards` | `kicker`, `heading`, `items[] {label, icon, kw}` (3–5) | Liệt kê ý ngang hàng |
| `rings` | như cards (3–4) | Kỹ năng / phẩm chất |
| `timeline` | `kicker`, `heading`, `steps[] {title, desc, kw}` (2–5) | Quy trình, lịch sử, các bước |
| `stairs` | `kicker`, `heading`, `items[] {label, icon, kw}` (3–6) | Lộ trình thăng tiến, mức độ tăng dần |
| `hub` | `kicker`, `heading`, `center_icon`, `items[]` (đúng 4) | 4 hoạt động xoay quanh 1 chủ đề |
| `chart` | `kicker`, `heading`, `points[]` (tuỳ chọn), `side_title`, `side_text`, `note` | Xu hướng. **Không có số liệu thật → ghi `note` "minh hoạ"** |
| `compare` | `kicker`, `heading`, `left/right {title, kw, icon, points[]}` (≤ 4 ý/bên) | So sánh A – B |
| `quote` | `quote`, `by` | Trích dẫn, câu chốt cảm xúc |
| `closing` | `kicker`, `title`, `tagline`, `url` | Kết thúc |

### Bộ cảnh lịch sử (dùng được với mọi style; đẹp nhất với `history-archive` / `history-lacquer`)
| type | data | Dùng khi |
|---|---|---|
| `dateline` | `kicker`, `year`, `date`, `place`, `headline`, `seal` (chữ trong triện, cho phép `<br>`), `seal_kw`, `items[] {label, icon, kw}` (≤ 3) | Mốc thời gian: số năm hiện dần, triện son "đóng dấu" đúng lúc đọc `seal_kw` |
| `map` | `kicker`, `heading`, `bounds [Tây, Nam, Đông, Bắc]`, `pins[] {name, label, lat, lon, kw, primary}`, `routes[] {from, to, label, kw, bend}`, `labels[] {text, lat, lon, size}`, `zoom` (1–1.3), `note`, `image` (bản đồ nền có quyền dùng) | Địa điểm, tuyến hành trình. Camera trôi tới ghim mới nhất |
| `figure` | `kicker`, `name`, `years`, `role`, `facts[] {text, kw}` (≤ 3), `image` | Nhân vật. Không có `image` → hình bóng minh hoạ (có ghi chú) |
| `document` | `kicker`, `title`, `lines[] {text, kw}` (≤ 5), `source` | Ghi chép/trích văn bản: từng dòng "viết tay" hiện ra |
| `chain` | `kicker`, `heading`, `nodes[] {tag, icon, label, desc, kw}` (3–4) | Bối cảnh → diễn biến → kết quả → ý nghĩa |
| `archive` | `kicker`, `image`, `caption`, `source`, `kw`, `kenburns [x, y]` | Ảnh tư liệu trong khung giấy rách, băng dính, zoom chậm |

### Cảnh 3D (`scene3d`)
```json
{"type": "scene3d", "narration": "Quân giặc tiến vào. Khi triều rút, bãi cọc lộ ra. Thuyền giặc vướng cọc.",
 "data": {"world": "song-bai-coc", "title": "938", "subtitle": "Sông Bạch Đằng",
          "shots": [{"shot": "doan-thuyen"}, {"shot": "trieu-rut", "kw": "triều rút"}, {"shot": "va-coc", "kw": "Thuyền giặc"}]}, "hold": 1.5}
```
- Xem bối cảnh và cú máy có sẵn: `vf motion worlds`. Tên sai → báo lỗi ngay khi đọc kịch bản.
- Cú máy đầu chạy từ đầu cảnh; các cú sau cắt ngay trước khi đọc `kw` (viết theo đúng thứ tự trong lời đọc). Mỗi cú nên ≥ 3 s, `va-coc` ≥ 4 s.
- `title`/`subtitle` (tuỳ chọn) chỉ hiện trong cú máy đầu. `note` mặc định "Cảnh dựng 3D minh hoạ", luôn hiện.
- `"sfx": true` tự thêm trống, tiếng nước rút, tiếng va cọc đúng lúc. `vf motion stills` cho 1 ảnh mỗi cú máy.
- Cần Google Chrome + GPU để nhanh; không có thì tự chuyển sang vẽ bằng CPU (rất chậm).
- **Chỉ dùng khi bối cảnh khớp chủ đề**; hình 3D là minh hoạ, ghi rõ phần nào không có nguồn trong `sources.md`.
- Thêm bối cảnh: viết `vf/motion/worlds/<tên>.js` (theo mẫu `song-bai-coc.js`) và khai báo trong `vf/motion/world3d.py`.

Cấp kịch bản: `"captions": true` → phụ đề hiện từng từ cháy vào video; `"sfx": true` → âm thanh tạo bằng thuật toán (lật giấy khi chuyển cảnh, tick khi hiện ý, đóng dấu, bút viết, ghim bản đồ, vút khi vẽ tuyến, màn trập ảnh).
**Bản đồ:** bờ biển Natural Earth (không có biên giới). Bản đồ có lãnh thổ Việt Nam **bắt buộc** có `labels` "QĐ. Hoàng Sa", "QĐ. Trường Sa". Ghi `note` "Sơ đồ minh hoạ".
Ảnh (`image`): đường dẫn tương đối so với project; chỉ dùng ảnh có quyền, ghi `source`.

Icon có sẵn: bell bed dish cal mega chart chat globe team heart star tent phone plane flag book cap bulb gear money clock check cross map home leaf fire user scroll quill seal ship school lamp sword.

Style (`vf motion styles`): edu-navy · whiteboard · paper-cutout · cinematic-dark · compare-split · history-archive · history-lacquer. Thêm style = thêm `vf/motion/styles/<tên>.css` + `<tên>.md`.

Quy tắc nội dung: chỉ đưa dữ kiện kiểm chứng được (ghi nguồn trong `sources.md` cạnh motion.json); không logo/thương hiệu của tổ chức khi chưa được phép; không dùng tên/ảnh người thật nổi tiếng.
