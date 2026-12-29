// Trang Hướng dẫn. Tên nút trong “…” phải đúng như trên giao diện: tests/test_ui.py kiểm việc này.
import { main, h, drawPlayer } from './lib.js';

const P = {
  truyen: ['Truyện audio', [
    ['Tạo truyện', 'Ở trang Dự án bấm “+ Truyện audio”, đặt tên và dán truyện. Dòng như “Chương 1: Bến sông” sẽ mở chương mới. Chỉ dùng truyện bạn có quyền đăng.'],
    ['Chọn giọng', 'Sang bước Giọng, bấm “Giọng & cách đọc”, chọn giọng người dẫn. Truyện có lời thoại thì bấm “Đoán vai bằng Qwen3”, xem lại vai của từng câu rồi chọn giọng cho mỗi vai.'],
    ['Thu và nghe', 'Bấm nút thu các câu còn thiếu. Xong thì bấm “Nghe liền mạch”. Câu nào đọc sai, bấm “Thu lại”, hoặc mở “Các lượt” để chọn lượt khác. Từ hay đọc sai thì ghi cách đọc trong “Giọng & cách đọc”.'],
    ['Nhiều chương', 'Ở bước Truyện, bấm “+ Thêm chương” để thêm dần, hoặc “Sửa”, “Xoá”, mũi tên để chỉnh từng chương. Truyện dán vào chưa chia chương thì đặt con trỏ vào đoạn mở chương rồi bấm “Tách chương tại con trỏ”. Xoá chương thì giọng đã thu của chương đó cũng mất.'],
    ['Làm nhanh', 'Chỉ cần tiếng thì sau khi chọn giọng bấm “Làm nhanh”, chọn chương cho video: máy thu, nghe kiểm rồi xuất MP4 hoặc M4A luôn, dùng một ảnh nền hoặc một màu, không vẽ ảnh AI. Còn câu khớp thấp thì máy dừng; nghe câu đó, bấm “Đã nghe” hoặc “Thu lại”, rồi bấm “Làm nhanh” lần nữa.'],
    ['Tốc độ đọc', 'Ở bước Giọng, kéo thanh “Tốc độ đọc” rồi bấm nghe một câu để thử. Không phải thu lại; bản xuất sau sẽ theo tốc độ mới, bản cũ giữ nguyên. Phim tư liệu cũng vậy, hình và chữ tự khớp theo.'],
    ['Hình và nhạc', 'Chọn một trong bốn kiểu nền: “Một màu”, “Ảnh của bạn”, “Clip lặp”, “AI vẽ từng chương”. Thêm nhạc của bạn hoặc bấm “Tạo một bản 2 phút”.'],
    ['Xuất', 'Bấm “Dựng thử” để nghe mức nhạc và xem hình. Vừa ý thì chọn “Chọn chương” để đưa vài chương vào một video (nút “Chưa xuất” chọn giúp phần còn lại), “Chia thành tập” để xuất nhiều video một lúc, hoặc “Cả truyện”.'],
    ['Kiểm tra và đăng', 'Xem các mục đo, sửa tiêu đề và mô tả rồi chép sang YouTube. Nghe trọn video một lần, sau đó bấm “Chốt bản này”.']]],
  phim: ['Phim tư liệu', [
    ['Tạo phim', 'Ở trang Dự án bấm “+ Phim tư liệu”, đặt tên và dán lời đọc: mỗi dòng một câu, dòng trống sang chương mới. Kiểm lại ngày, tên, số liệu với nguồn trước khi thu.'],
    ['Thu giọng', 'Bấm “Giọng & cách đọc” để chọn giọng người dẫn, thu rồi nghe lại. Lời nhân vật lịch sử không dùng giọng AI: ở bước Kịch bản, đánh dấu câu đó là “Tiếng gốc”, hoặc để người dẫn đọc.'],
    ['Thêm nguồn hình', 'Sang bước Hình, bấm “+ Phim, ảnh từ máy”, dán link YouTube, hoặc bấm “+ Đồ hoạ”. Bấm vào từng nguồn để ghi dòng nguồn và cắt bỏ mép, logo của đài.'],
    ['Gắn hình vào lời', 'Bấm vào đúng từ mà bạn muốn đổi hình, chọn nguồn và giây bắt đầu, rồi bấm “Lưu cảnh”. Thu lại giọng thì hình tự khớp theo từ đó.'],
    ['Nhạc và chữ', 'Chọn nhạc cho từng chương. Bấm vào một từ để hiện ngày tháng, chữ lớn hoặc tiếng động đúng lúc.'],
    ['Xuất', 'Bấm “Xem thử 540p” trước. Sửa xong thì bấm “Xuất bản đầy đủ”.'],
    ['Kiểm tra và chốt', 'Bấm vào chỗ chưa đạt để xem đúng thời điểm đó. Nghe trọn phim một lần rồi bấm “Chốt bản này”.']]],
  khac: ['Loại khác', [
    ['Tạo dự án', 'Bấm “+ Loại khác”: đồ hoạ chuyển động, hoạt hình nhân vật 2D hoặc phim docu. Dự án mở ra với nội dung mẫu.'],
    ['Thay nội dung', 'Sửa ở mục Nội dung. File kịch bản cảnh khá dài, bạn có thể nhờ Claude Code viết vào đúng dự án đó rồi quay lại đây.'],
    ['Xem trước', 'Đồ hoạ và hoạt hình: bấm “Tạo ảnh mẫu” để xem từng cảnh trước khi bấm “Dựng phim”.'],
    ['Phim docu', 'Đưa tài liệu nguồn vào mục Nội dung rồi cho đội agent chạy. Đọc kỹ bảng dữ kiện và kịch bản trước khi duyệt; chưa ổn thì ghi cần sửa gì và trả về. Clip tạo trên Google Flow, đưa lên bằng nút “Đưa nhiều clip lên”.']]],
  giong: ['Giọng nhân bản', [
    ['Chuẩn bị mẫu', 'Cần 3–8 giây chỉ có một người nói, rõ tiếng, không nhạc nền, không vang. Phải được chủ giọng đồng ý.'],
    ['Thêm giọng', 'Vào Kho giọng, chọn file, tua tới đoạn hay nhất, bấm “Bắt đầu từ chỗ đang phát” rồi “Nghe đoạn chọn”. Điền tên, đánh dấu đã được đồng ý, bấm “Thêm vào kho giọng”.'],
    ['Nghe thử', 'Gõ một câu có số và tên riêng rồi bấm “Đọc thử”. Nghe chưa giống thì thử một đoạn mẫu khác; mẫu gần với kiểu đọc bạn muốn cho kết quả sát hơn.'],
    ['Xoá giọng', 'Bấm “Xoá” cạnh giọng nhân bản. Mẫu giọng mất hẳn, các câu đã thu vẫn còn.']]],
  loi: ['Khi gặp lỗi', [
    ['Việc báo “Chờ GPU”', 'Chương trình khác đang dùng card đồ hoạ. Tắt chương trình đó, việc sẽ tự chạy tiếp.'],
    ['Việc “Bị ngắt”', 'Cửa sổ terminal đã bị đóng khi việc đang chạy. Mở lại VF Studio rồi bấm chạy lại; phần đã xong được giữ.'],
    ['“Mất kết nối”', 'VF Studio đã tắt. Mở lại bằng biểu tượng hoặc lệnh vf ui, rồi tải lại trang.'],
    ['Nguồn hình “Thiếu file”', 'File đã bị chuyển hoặc xoá. Bấm vào nguồn đó, chọn “Chọn lại file”. Các cảnh đã gắn được giữ nguyên.'],
    ['Cảnh hiện “Gắn lại”', 'Bạn đã sửa lời làm mất từ mà cảnh bám vào. Bấm vào cảnh và chọn từ mới.'],
    ['Khớp lời thấp', 'Máy nghe lại khác với lời viết, thường vì tên riêng hoặc từ nước ngoài. Nghe thử: đọc đúng thì giữ, đọc sai thì ghi cách đọc trong “Giọng & cách đọc” rồi thu lại.'],
    ['Lỗi khác', 'Mở file projects/_studio/tien_trinh.log, chép đoạn cuối và hỏi Claude Code.']]]
};
const KEEP = [['Giữ cửa sổ terminal mở', 'Đóng trình duyệt thì việc vẫn chạy; đóng terminal thì việc dừng.'], ['Phim nằm ở đâu', 'Trong projects/<tên dự án>/ban_xuat/. Mỗi lần xuất là một file mới, bản cũ không bị đè.'],
  ['Sao lưu', 'Chép cả thư mục projects sang ổ khác. Thư mục này không nằm trong git.'], ['Đổi tên, xoá dự án', 'Bấm “Đổi tên” hoặc “Xoá” ở trang Dự án. Xoá là mất hẳn cả thư mục lẫn dữ liệu trong kho; tư liệu mà dự án khác cũng dùng thì còn.'], ['Bản đã chốt', 'Chỉ xem được. Muốn sửa tiếp thì tạo bản sao ở bước cuối.'], ['Trước khi đăng', 'Tự nghe trọn video. Máy đo được âm lượng và lời, không đánh giá được giọng có hay, có đúng giọng Bắc hay không.']];

export function pageHelp(tab) {
  const k = P[tab] ? tab : 'truyen'; document.title = 'Hướng dẫn · VF Studio';
  main.replaceChildren(h('h1', {}, 'Hướng dẫn'), h('nav', { className: 'seg', 'aria-label': 'Phần hướng dẫn', style: 'margin:14px 0 18px' }, Object.entries(P).map(([v, [t]]) => h('a', { href: '#/huong-dan/' + v, className: v === k ? 'on' : '', 'aria-current': v === k ? 'true' : null }, t))),
    h('div', { className: 'two' }, h(k === 'loi' ? 'div' : 'ol', { className: 'guide' }, P[k][1].map(([t, x]) => h(k === 'loi' ? 'div' : 'li', {}, h('h2', {}, t), h('p', {}, x)))),
      h('div', { className: 'panel' }, h('h2', {}, 'Cần nhớ'), KEEP.map(([t, x]) => h('p', {}, h('b', {}, t + '. '), x)))));
  drawPlayer();
}
