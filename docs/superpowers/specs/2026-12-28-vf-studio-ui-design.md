# VF Studio: giao diện localhost cho Video Factory

Ngày: 28/12/2026 · Trạng thái: **người dùng đã duyệt bản 2 ngày 28/12/2026**.

## 1. Mục đích
Người dùng tự dựng video từ đầu đến cuối trên trình duyệt, không phải gõ lệnh, sửa JSON hay viết script Python riêng cho từng video. Có **hai quy trình chính ngang nhau**:
- **Truyện audio:** dán truyện → chọn giọng và vai → nghe, sửa → hình nền, nhạc → xuất MP4 kèm chương YouTube.
- **Phim tư liệu:** lời đọc → giọng → gắn phim/ảnh theo từng câu → nhạc, chữ → xuất MP4.

**Yêu cầu của người dùng:** UI chạy localhost, đơn giản hoá việc dựng video, có phần clone giọng VieNeu, làm đủ tất cả các phần (phòng thu giọng, phim tư liệu, bảng điều khiển `vf`), và có cả video truyện audio, không chỉ phim tài liệu.

**Đạt khi**, chỉ dùng UI và đạt tiêu chuẩn trong `CLAUDE.md`:
1. Một truyện mới nhiều chương, do người dùng chọn, thành MP4 có phụ đề, chương và mô tả YouTube.
2. VNR202 "21 năm 7 tháng" dựng xong thành MP4.

## 2. Hiện trạng
| Phần | Đang có | Vấn đề |
|---|---|---|
| Phim `vf` (story, docu, motion, puppet) | Chạy bằng `project.yaml`, có cache, cổng duyệt, gói review | Chỉ dùng qua dòng lệnh |
| Phim tư liệu (HCM202, VNR202) | Script trong `projects/*/cong_cu/` | Mã chép từ phim này sang phim kia; danh sách cảnh gõ tay |
| Truyện audio (`story`) | Tách chương, 6 kiểu truyện, nhiều vai, nhạc và ảnh local, kiểm tra, mô tả YouTube. `story_demo_flux` đã chạy tới cổng duyệt cuối | Phải sửa YAML; mỗi câu một lượt thu; Whisper chỉ nghe 10% số câu; không chọn hay thu lại từng câu theo ý mình được |
| Clone giọng | `thu_loi.py`: thu tối đa 3 lượt (6 khi thu lại câu chỉ định), Whisper chấm, giữ lượt tốt nhất | Đường dẫn mẫu giọng và từ điển đọc nằm trong mã; các lượt khác bị bỏ |
| `vf` với VieNeu | `vf/core/tts/providers/vieneu.py` nhận file giọng mẫu | Mỗi câu một lượt, không so nhiều lượt |
| VNR202 | Đã thu đủ 101/101 câu, khớp lời thấp nhất 0,917 | Chưa có nhạc, chưa có danh sách cảnh dạng dữ liệu, chưa có script dựng |

**Lỗi của `story` cần sửa** (thấy khi đọc mã, chưa chạy thử để xác nhận):
- Chưa đọc được `.docx`.
- `vf agents run` làm phụ đề từ chữ đã đổi cho máy đọc, nên "1945" sẽ hiện thành chữ đọc số.
- Mã câu theo vị trí; chèn một đoạn thì các đoạn sau trong chương đổi mã.

`projects/` không nằm trong git, nên dữ liệu phim chỉ có trên máy này.

## 3. Phạm vi
**Có:** quy trình 6 bước cho truyện audio, quy trình 6 bước cho phim tư liệu, kho giọng và phòng thu dùng chung, hàng đợi việc, bảng điều khiển cho docu, motion, puppet.

**Không có trong bản này:**
- Đăng YouTube, xoá file phim, `git push`.
- Tài khoản, truy cập từ máy khác, điện thoại.
- Dựng tự do kiểu Premiere (nhiều lớp, kéo từng khung hình).
- Sáng tác hoặc tải truyện từ web. Người dùng đưa văn bản mình có quyền dùng vào.
- Gộp với `~/Desktop/Text2Audio` và `~/Desktop/AudioBookKJ-v2.1`. Bản này chưa khảo sát mã của hai công cụ đó và giữ nguyên hai thư mục.
- Tự viết kịch bản hoặc tự vẽ cảnh mới theo ý riêng. Hai việc này vẫn làm với Claude Code, rồi đưa kết quả vào UI.
- Chạy các skill clip dọc (`/vox`, `/stick-figure`…). UI chỉ nhận file MP4 của chúng.

**Coi là hỏng nếu:** ghi đè bản đã chốt; mất lượt thu đã chọn; tạo giọng cho nhân vật lịch sử; hoặc vẫn phải sửa mã cho từng phim mới.

## 4. Các cách làm đã cân nhắc
| Cách | Được | Mất |
|---|---|---|
| **1. FastAPI + HTML/JS thuần (chọn)** | Dùng lại trực tiếp mã Python; FastAPI đã có trong môi trường `video-factory`; không cần bước build; tự do làm màn hình gắn hình | Phải tự viết các thành phần giao diện |
| 2. Gradio | Đã cài sẵn, làm phòng thu giọng nhanh | Khó làm dải thời gian, bấm vào từ để đổi cảnh, bảng hơn 100 câu |
| 3. React + Vite | Nhiều thành phần có sẵn | Thêm một bộ công cụ và bước build cho ứng dụng một người dùng |

Người dùng giao phần kỹ thuật; đây là lựa chọn của Claude.

## 5. Màn hình
```
┌ VF Studio ─ [Dự án] [Kho giọng] [Hàng đợi 1▶ 2⏳] ─ GPU 6,1/16 GB ┐
│ VNR202 · 21 năm 7 tháng                         Bản nháp · 10:40   │
│ ① Kịch bản ✔  ② Giọng 101/101  ③ Hình 12/101  ④ Nhạc & chữ         │
│ ⑤ Xuất phim   ⑥ Kiểm tra & chốt                                    │
├───────────────────────────────────┬────────────────────────────────┤
│ 0000 Tháng 3 năm 1988. Miền Bắc…  │  [ xem trước khung hình ]      │
│   ▶ 5,0s  khớp 1,00  ✔ đã nghe    │  P1 · 134,0s → 138,2s          │
│   [P1 134s]──[P1 138s]            │  Nguồn: …          [Đổi cảnh]  │
│ 0001 Năm sau, 1989…               │  Kho: phim | ảnh | đồ hoạ      │
└───────────────────────────────────┴────────────────────────────────┘
```

### 5.1 Dùng chung
| Màn hình | Người dùng làm gì |
|---|---|
| **Dự án** | Xem mọi video trong `projects/`; bấm **+ Truyện audio** hoặc **+ Phim tư liệu**; thấy bước còn thiếu. Bản đã chốt chỉ xem |
| **Kho giọng** | Chọn giọng VieNeu có sẵn, hoặc clone: tải audio/video, chọn đoạn 3–8 giây, nghe thử, đặt tên, ghi giọng của ai và đã được đồng ý. Giọng clone xoá được; xoá là mất hẳn mẫu giọng, câu đã thu vẫn còn |
| **Hướng dẫn** | Các bước cho từng loại phim, giọng nhân bản, và cách xử lý khi gặp lỗi |
| **Hàng đợi** | Xem tiến độ, nhật ký, dừng việc, sắp thứ tự để máy chạy qua đêm |
| **Bảng `vf`** | Docu, motion, puppet: sửa cấu hình, chạy, contact sheet, nhập giọng AI Studio. Docu thêm duyệt/trả về; motion/puppet thêm ảnh mẫu từng cảnh |

### 5.2 Truyện audio
```
│ Cậu Bé Bên Sông                              Bản nháp · 3 chương   │
│ ① Truyện ✔  ② Giọng & vai ✔  ③ Nghe & sửa 118/120                  │
│ ④ Hình & nhạc  ⑤ Xuất video  ⑥ Kiểm tra & đăng                     │
├──────────────┬─────────────────────────────────────────────────────┤
│ Chương 1  ✔  │ ▶ Người dẫn  Ngày xưa, bên bờ sông…      khớp 0,99  │
│ Chương 2  ⚠2 │ ▶ Mẹ         Con đi đâu đấy?             khớp 0,71  │
│ Chương 3  ⏳  │              [Thu lại] [Lượt 1|2|3] [Sửa cách đọc] │
└──────────────┴─────────────────────────────────────────────────────┘
```
| Bước | Người dùng làm gì |
|---|---|
| **① Truyện** | Dán chữ hoặc mở `.txt`, `.docx`; xem cách tách chương, đoạn rồi sửa; chọn một trong 6 kiểu: đọc truyện, kịch nhiều vai, kinh dị, sách nói, thiếu nhi, truyện ngắn tập |
| **② Giọng & vai** | Gán giọng cho người dẫn và từng nhân vật; để Qwen3 đoán vai và cảm xúc rồi sửa lại; nghe thử một đoạn trước khi thu cả truyện |
| **③ Nghe & sửa** | Thu theo chương; nghe liền mạch hoặc từng câu; lọc câu khớp thấp; thu lại; thêm từ khó vào từ điển của truyện |
| **④ Hình & nhạc** | Nền: clip lặp, ảnh chuyển động chậm, một màu, hoặc FLUX vẽ mỗi chương một ảnh (xem, vẽ lại từng ảnh). Nhạc: file có sẵn hoặc tạo theo không khí truyện; nghe thử mức nhạc dưới giọng |
| **⑤ Xuất video** | Xem thử 1 phút; xuất cả truyện, hoặc chọn các chương thành từng tập; có thể chỉ xuất file âm thanh |
| **⑥ Kiểm tra & đăng** | Đo theo tiêu chuẩn; sửa tiêu đề, mô tả, thẻ, chương do Qwen3 soạn; chép ra để tự đăng YouTube |

### 5.3 Phim tư liệu
| Bước | Người dùng làm gì |
|---|---|
| **① Kịch bản** | Sửa, thêm, tách, gộp, đổi thứ tự câu; chia chương; dán hàng loạt; đánh dấu câu là "người dẫn" hoặc "tiếng gốc của phim" |
| **② Giọng** | Cùng phòng thu với truyện: thu, nghe từng lượt, chọn lượt, thu lại, đánh dấu đã nghe |
| **③ Hình** | Thêm phim/ảnh từ máy hoặc link YouTube; bấm vào **một từ** để đổi cảnh tại đúng từ đó; chọn giây bắt đầu, khung cắt, dòng nguồn |
| **④ Nhạc & chữ** | Nhạc theo chương; mốc thời gian, chữ lớn, thẻ chương, phụ đề, logo |
| **⑤ Xuất phim** | Bản xem thử 540p một chương hoặc cả phim; bản đầy đủ 1080p |
| **⑥ Kiểm tra & chốt** | Đo theo tiêu chuẩn; bấm vào lỗi để nhảy tới thời điểm đó; chốt bản |

Ở cả hai quy trình, mỗi lần xuất là một file mới `v1`, `v2`….

**Cảnh đồ hoạ** có ba nguồn: (a) mẫu cảnh của `vf motion` như số liệu, so sánh, trích dẫn, bản đồ, mốc thời gian; (b) ảnh có chuyển động chậm; (c) file MP4 làm riêng bằng Claude Code. Cảnh vẽ tay riêng như phim HCM202 đi theo đường (c).

## 6. Kiến trúc
```
Trình duyệt ⇄ vf/ui (FastAPI, 127.0.0.1:8787) ⇄ hàng đợi ⇄ tiến trình con
                                                    ├ vf/voice    thu, chấm, chọn lượt
                                                    ├ vf/footage  mốc giờ, cắt, trộn, ghép
                                                    └ vf hiện có  run, agents, review
```

- **`vf/voice/`** (truyện và phim tư liệu dùng chung): gom ba phần giống nhau của các script `thu_loi.py`: cách đọc số và từ khó, thu nhiều lượt, chấm bằng Whisper. Từ điển đọc chuyển thành dữ liệu theo phim.
- **`vf/footage/`**: gom `dung.py` thành mã dùng chung, thêm loại dự án thứ năm `footage`. Chạy được cả bằng `vf run`, không phụ thuộc UI.
- **`vf/story`, `vf/agents` hiện có**: vẫn dựng truyện; đổi để dùng lượt thu người dùng đã chọn, và sửa các lỗi nêu ở mục 2.
- **`vf/ui/`**: máy chủ, hàng đợi và trang web. Không chứa logic dựng phim.
- **Lệnh mở:** `vf ui`, tự mở trình duyệt. Cổng 8000 trên máy đang có chương trình khác dùng, nên mặc định là 8787.

### Dữ liệu
Kịch bản, cấu hình và lựa chọn của mỗi phim nằm trong file ở thư mục phim, nên Claude Code và UI sửa được cùng một phim.

**Đổi ngày 28/12/2026 theo yêu cầu của người dùng:** tư liệu máy tạo ra không còn nằm trong `.vfcache` của từng phim mà vào kho chung `projects/_kho/`:
`kho.db` (SQLite) ghi loại, khoá, mô tả, cách tạo, phim nào dùng; file âm thanh, hình, phim để ngoài SQLite vì có file hàng trăm MB. Lượt thu và bản xuất vẫn ở thư mục phim, kho ghi đường dẫn tới chúng.

| File trong thư mục phim | Nội dung |
|---|---|
| `project.yaml` | Cấu hình chung, `type: story` hoặc `footage` |
| `input/truyen.txt` | Truyện: văn bản gốc, vẫn dùng thẻ `[Vai]` như hiện nay |
| `cau.json` | Truyện: mã câu cố định, vai, cảm xúc, lượt đã chọn. Sửa một đoạn chỉ phải thu lại đoạn đó |
| `loi.json` | Phim tư liệu: lời đọc, giữ định dạng hiện tại (`id`, `ch`, `t`) |
| `phim.json` | Phim tư liệu: nguồn hình, cảnh theo câu, chương, tiếng gốc, chữ, mốc thời gian, nhạc: thay cho `kich_hinh.py` |
| `giong/cau/<id>.wav`, `.json` | Lượt đang dùng, giữ định dạng hiện tại |
| `giong/luot/<id>/` | Mọi lượt đã thu, để chọn lại |
| `ban_xuat/` | Các bản xuất, có số phiên bản |

Kho giọng nằm ở `projects/_giong/`, cùng chỗ git đã bỏ qua, nên mẫu giọng không lên repo.

Vị trí đổi cảnh lưu theo **cụm từ trong câu**, không lưu theo giây. Thu lại giọng thì hình tự khớp lại. Nếu sửa lời làm mất cụm từ đó, UI báo cảnh cần gắn lại.

### Hàng đợi
- Mỗi lúc chỉ một việc nặng chạy, vì GPU có 16 GB và khoá trong `vf/core/gpu.py` chỉ có tác dụng trong một tiến trình.
- Mỗi việc là một tiến trình con: có phần trăm, nhật ký, nút dừng. Lỗi không làm sập UI.
- Trước khi chạy việc GPU, UI đọc VRAM trống; nếu script khác đang chiếm thì báo và chờ.
- Tắt trình duyệt không dừng việc. Tắt máy chủ giữa chừng thì việc được ghi là "bị ngắt", chạy lại sẽ bỏ qua phần đã xong.
- Tiến trình thu giọng giữ model trong VRAM 5 phút để thu lại từng câu không phải nạp lại; nhường ngay khi việc GPU khác tới lượt.

### Truyện dài
- Truyện có thể dài tới 5 giờ, nên thu và lưu theo từng câu, theo từng chương. Mất điện giữa chừng thì chạy tiếp từ câu dở.
- Đo ngày 23/12/2026 trên máy này: VieNeu cần 1,67 giây để tạo 12,08 giây giọng. [Inference] Truyện 1 giờ cần khoảng 8–9 phút cho một lượt đọc, chưa kể Whisper nghe lại, vẽ ảnh và xuất.
- Vì vậy truyện thu **một lượt** mỗi câu, Whisper nghe lại tất cả, chỉ câu khớp dưới 0,85 mới tự thu thêm. Phim tư liệu ngắn giữ cách thu tối đa 3 lượt.
- Danh sách câu tải theo chương để trang không bị chậm.

### An toàn
- Chỉ nghe ở 127.0.0.1; kiểm tra `Host` và `Origin` để trang web lạ không gọi được.
- Chỉ đọc/ghi trong `projects/`; chặn đường dẫn đi ra ngoài.
- Ghi file qua file tạm rồi đổi tên, giữ 20 bản cũ gần nhất. Nếu file đã bị Claude Code sửa sau khi UI mở, UI báo xung đột, không ghi đè.
- Bản đã chốt bị khoá, muốn sửa phải tạo bản sao.
- UI không có nút xoá phim, nguồn hay lượt thu.

## 7. Quy tắc nội dung được đưa vào UI
- **Truyện hư cấu:** mỗi nhân vật được gán một giọng AI riêng.
- **Phim tư liệu:** chỉ "người dẫn" được gán giọng AI. Lời nhân vật thật chỉ dùng tiếng gốc hoặc do người dẫn đọc.
- Kho giọng bắt buộc ghi chủ giọng và sự đồng ý trước khi dùng.
- Phim tư liệu: mỗi phim/ảnh phải có dòng nguồn, hoặc được đánh dấu rõ là không ghi trên hình. Thiếu thì không chốt được.
- Khi chốt, người dùng phải tự xác nhận đã nghe trọn video. Máy không nghe thay được.
- Ngưỡng: khớp lời ≥ 0,85; -16 ± 1,5 LUFS; true peak ≤ -1 dBFS; không lặng > 3 giây với phim, > 4 giây với truyện; phụ đề không chồng.

## 8. Các giai đoạn
Mỗi giai đoạn kết thúc bằng một thứ dùng được ngay.

| # | Việc | Xong khi |
|---|---|---|
| **1. Khung UI + phòng thu giọng** | `vf/voice`, `vf ui`, hàng đợi, Dự án, Kho giọng, màn hình lời và giọng dùng chung | Mở VNR202 thấy đủ 101 câu và mở được truyện mẫu; thu lại một câu, chọn lượt, nghe được; dừng giữa chừng không mất lượt cũ |
| **2. Truyện audio trọn gói** | Sáu bước ở mục 5.2, đọc `.docx`, vai, ảnh, nhạc, xuất, mô tả YouTube, sửa lỗi phụ đề số | Một truyện mới nhiều chương thành MP4 qua UI, đạt ngưỡng ở mục 7 |
| **3. Bộ dựng phim tư liệu** | `vf/footage`: mốc giờ, cắt phim, trộn tiếng, phụ đề, ghép | Nạp dữ liệu HCM202, mốc của 84 mục lời và 102 cảnh lệch không quá 1 khung so với `tam/moc.json`; không ghi gì vào thư mục HCM202 |
| **4. Phim tư liệu trên UI** | Gắn hình, tải YouTube, cảnh đồ hoạ, nhạc, chữ, xuất, kiểm tra, khoá bản chốt | Xuất trọn VNR202 qua UI, đạt ngưỡng ở mục 7 |
| **5. Bảng điều khiển `vf`** | Cấu hình, chạy, ảnh mẫu, review, giọng AI Studio cho docu, motion, puppet | Không mở terminal: chạy được dự án mẫu của cả ba loại; duyệt/trả về được với docu |
| **6. Hoàn thiện** | Biểu tượng mở nhanh, hướng dẫn, cập nhật `README.md` và `CLAUDE.md`, sửa lỗi sau khi dùng thật | Người dùng tự làm một truyện và một phim tư liệu ngắn, từ đầu tới MP4 |

Truyện audio đứng trước vì bộ dựng truyện đã có sẵn, nên ra video hoàn chỉnh sớm nhất. Phòng thu ở giai đoạn 1 dùng cho cả hai.

## 9. Kiểm thử
- `pytest` cho cách đọc số, tính mốc giờ, ghi file, chặn đường dẫn, hàng đợi. Dùng engine `dummy`, không cần GPU.
- Truyện: chèn một đoạn vào giữa thì chỉ đoạn đó cần thu; phụ đề giữ nguyên chữ số; dừng rồi chạy tiếp không thu lại câu đã xong.
- So mốc giờ với HCM202 như giai đoạn 3.
- Playwright mở UI và đi qua luồng chính sau mỗi giai đoạn.
- Các test hiện có vẫn phải đạt.

## 10. Rủi ro
| Rủi ro | Xử lý |
|---|---|
| VieNeu cho kết quả khác nhau mỗi lần thu | Giữ mọi lượt, không tự thay lượt đã được người dùng chọn |
| Hai bản `thu_loi.py` đọc số khác `textnorm.py` (ví dụ "linh"/"lẻ") | `vf/voice` theo cách đọc của `thu_loi.py`, không đổi `textnorm.py` của phim cũ |
| Qwen3 gán nhầm vai trong truyện nhiều nhân vật | Người dùng xem và sửa vai trước khi thu; thẻ `[Vai]` trong văn bản luôn được ưu tiên |
| Mẫu `vf motion` không giống nét vẽ tay của HCM202 | Dùng cho số liệu và chữ; cảnh vẽ riêng nhập bằng MP4 |
| Phim YouTube có bản quyền | Lưu link, kênh, ngày tải vào nguồn; UI không khẳng định được quyền sử dụng |

## 11. Để người viết mã quyết định
Tên hàm và API, cách chia file, kiểu gửi tiến độ, bố cục chi tiết và màu sắc, cách tạo ảnh thu nhỏ, định dạng chi tiết của `phim.json` miễn là chứa đủ dữ liệu của `kich_hinh.py`.
