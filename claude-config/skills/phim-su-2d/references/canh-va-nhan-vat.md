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
