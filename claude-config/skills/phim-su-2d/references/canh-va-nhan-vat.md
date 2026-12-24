# Cảnh và nhân vật

Mẫu chạy được: `examples/puppet_demo/`. Định dạng gốc đầy đủ: `third_party/2d-long-form/references/story-format.md`. Dưới đây là phần thêm và phần khác.

## Trang phục (`cast`)
| Khoá | Giá trị cho phim sử |
|---|---|
| `outfit` | `ao_the` (áo dài the nam), `ao_dai` (nữ), `ao_nau` (nông dân), `quan_phap` (quan chức, lính thời thuộc địa), `suit` |
| `hat` | `khan_xep`, `non_la`, `khan_mo_qua`, `mu_coi`, `fedora`, `none` |
| `color`, `trousers`, `hat_col` | mã hex |

`check` cảnh báo khi dùng `hoodie`, `tshirt`, `sweater`. Tên lạ làm lệnh dừng.
Các bộ này hợp với cuối thế kỷ 19 – đầu thế kỷ 20. Thời khác phải tra trang phục trước, rồi thêm bộ mới vào `vn.py`.

## Bối cảnh (`set`)
| Tên | Cảnh | Khoá thêm |
|---|---|---|
| `truong` | mặt tiền trường trên phố cổ | `sign` |
| `lophoc` | lớp học | `board`: danh sách dòng trên bảng |
| `phoco` | dãy phố mái ngói | `signs`: tên cửa hiệu |
| `dinh` | sân đình, diễn thuyết | `sign` |
| `lang` | làng quê, luỹ tre | |
| `congso` | công sở thời thuộc địa | `sign` |

`time`: `day`, `dusk`, `night`. Ghi rõ `time`, vì mặc định của engine là đêm.
Không dùng `office`, `home`, `street`, `skyline` cho phim sử: đó là đồ đạc và nhà phố hiện đại.

## Mâm cơm và đồ hiện đại
- Trang phục thời nay: `ao_phong`, `so_mi`. `gia: true` thêm nếp nhăn; tóc bạc dùng `hair_col`.
- Bối cảnh: `phongan` (phòng ăn hiện đại), `nhaxua` (trong nhà làng quê).
- Cảnh `mamcom`: `style: nay|xua`, `chars` (thêm `phone: true` hoặc `{"down": mốc}`), `empty` (vị trí ghế và bát trống), `bowls`, `call: {who, at}` (điện thoại gọi hình dựa vào bát trống).

## Sơ đồ khái niệm (`vf/puppet/sodo.py`)
- `soiday`: `chars` (có `at` thì hiện theo mốc) và `ropes: [{from, to, at, label, color}]`.
  Sợi dây có `fray: mốc` thì mảnh dần, sờn và chùng xuống.
- `tebao`: ba sợi dây dệt thành tế bào quanh `chars`; `mode: body` là nhiều tế bào ghép thành cơ thể; `warp: mốc` làm tế bào đổi hình; `ready: true` bỏ phần dệt.
- `cau`: nhà – cầu – xã hội; `bridge`, `go` là mốc, `who` là người đi qua; cả nhà cùng đi thì dùng `chars: [{id, s}]`, người đầu danh sách đi trước; `to` là x dừng lại. Bối cảnh `phongtro`: phòng trọ sinh viên.
- `mamcom` thêm: `ghost: {who, at}` là bóng mờ người vắng mặt trên ghế trống; `apart: {at, to: [x,…]}` đẩy mọi người ra xa nhau cùng ghế và bát.
- `colai`: nhà xưa đông người co lại thành nhà nhỏ tại mốc `shrink`; nhân vật có `go: true` thì rời đi, `to` là x mới của người ở lại.
- `nguoi`: số lớn `text` cạnh hình người; `count: 3.5` cần đúng 4 `chars`, người cuối chỉ hiện một nửa; `unit`, `source` (dòng nguồn), `at`, `num_at`.
- Cuộc gọi: `call: {who, at, answer}` – trước mốc `answer` máy còn đổ chuông; `ready: true` thì điện thoại đã dựng sẵn từ đầu cảnh; `phone: {down, gone: true}` thì điện thoại rời tay hẳn. Sợi dây có `mend: mốc` thì từ sờn thành chắc lại; nhân vật `soiday` có `move: {at, to}` thì bước tới x mới. Icon `bat`: bát sạch.
- `ruabat`: `who` rửa chồng `stack` bát, `style` nay | xua; từ mốc `at` bát chuyển dần sang bên sạch; `chars` là người đứng cạnh.
- `cay`: cây cắt lớp đất; rễ mọc ở mốc `roots`, tán ở mốc `crown`; `chars` đứng cạnh.
- Icon thêm: `can` (cân bình đẳng), `nhan` (nhẫn cưới), `luat` (sách luật, chữ bìa trong `lines`). Thẻ `the` nhận thêm `n` (số khác) và `sub` (dòng phụ).
- `the`: thẻ đánh số `cards: [{title, icon, at}]`; bỏ `icon` thì thẻ chỉ hiện số. Icon thêm: `noi` (nôi em bé), `gao` (lúa và bao gạo).
- `stamp` khó đọc trên nền nhiều chi tiết: dùng `labels` màu `red`.

## Nhiều giọng
- Trong `script.txt`, dòng `BÀ: ...` được đọc bằng giọng `tts.cast.bà`; tiền tố không đọc lên. Tên viết hoa chưa khai báo trong `cast` làm lệnh dừng.
- `speed` của từng giọng áp dụng cả cho file `aistudio`.
- `labels` phóng theo máy quay: cảnh có `cam.zoom` lớn thì đặt `x`, `y`, `size` theo toạ độ của cảnh gốc.

## Cảnh có thay đổi
- `map`: `places: [{name, lon, lat, at, side}]` là toạ độ thật, `bounds: [Tây, Nam, Đông, Bắc]`, `route: false` để bỏ sợi chỉ đỏ. Hai quần đảo nằm ngoài khung thì tự hiện ở ô phụ.
- `crowd`: `folk: "dan"` hoặc `"hocsinh"`.
- `versus` luôn có huy hiệu "VS". Chỉ dùng khi hai bên thật sự đối lập.

## Bố cục đã kiểm chứng trên bản mẫu
- `lower_third` chiếm góc trái dưới: đặt nhân vật từ x ≥ 1200.
- Góc phải dưới có logo kênh: không đặt chữ ở đó.
- Nhãn dài hơn 10 ký tự: `size` ≤ 100 và `x` trong khoảng 480–1440.
- `s: 0.8` cho học trò đứng cạnh thầy.
- Mỗi cảnh 3–8 giây; không quá hai cảnh cùng loại liền nhau; cảnh dài cần 2 beat hoặc nhãn.
- Con số trong lời đọc phải hiện trên hình (`counter`, `chart` hoặc nhãn), và phải có trong `sources.md`.
