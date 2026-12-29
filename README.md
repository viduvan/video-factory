# Video Factory (vf)

Bộ công cụ dựng video từ đầu đến cuối trên máy này. Cách dùng chính là giao diện web **VF Studio**; mọi việc cũng chạy được bằng lệnh `vf`.

## Mở VF Studio
```bash
conda activate video-factory
pip install -e ".[ui]"        # một lần
vf ui --tao-bieu-tuong        # một lần: tạo biểu tượng trong danh sách ứng dụng và ngoài màn hình
vf ui                         # hoặc bấm biểu tượng VF Studio
```
Trình duyệt tự mở http://127.0.0.1:8787. Giữ cửa sổ terminal mở trong lúc làm; đóng cửa sổ hoặc Ctrl+C là tắt. Bấm biểu tượng khi VF Studio đang chạy thì chỉ mở trang.
**Hướng dẫn từng bước** nằm ngay trong giao diện, mục *Hướng dẫn*. Muốn bỏ biểu tượng: xoá `~/.local/share/applications/vf-studio.desktop` và `vf-studio.desktop` ngoài màn hình.

## Các loại phim
| Loại | Dùng cho | Đầu vào | Đầu ra |
|---|---|---|---|
| `story` | Truyện audio, tới 5 giờ (6 kiểu) | `.txt`, `.docx` | MP4 hoặc M4A, SRT, chương YouTube |
| `footage` | Phim tư liệu ghép từ phim, ảnh, đồ hoạ | `loi.json` + `phim.json` | MP4 1080p có phụ đề, SRT |
| `docu` | Phim ngắn từ clip AI (kiểu ĐKNT 1907) | `scenes.json` + clip (Flow/Veo) | MP4 không phụ đề, MP4 phụ đề VI/EN, ASS/SRT, metadata |
| `motion` | Đồ hoạ chuyển động | `motion.json` | MP4 |
| `puppet` | Hoạt hình nhân vật 2D | `story.json`, `script.txt` | MP4 |

> Nguyên tắc: **timeline là dữ liệu**. Không gõ tay mốc giây. Sửa file → `vf run` → chỉ phần thay đổi được làm lại (cache theo hash).

## Cài đặt để dùng bằng lệnh
```bash
pip install -e ".[dev]"          # + ".[gemini]" / ".[edge]" khi chốt engine
# cần ffmpeg + ffprobe trong PATH
vf info                           # xem engine & preset đang có
pytest -q                         # vài phút; dùng giọng giả, không cần GPU
```

## Dùng nhanh
```bash
vf init story projects/truyen1    # tạo dự án từ mẫu
vf run projects/truyen1/project.yaml
vf run projects/truyen1/project.yaml --only tts      # chỉ ingest + TTS + audio + SRT
vf init docu projects/phim1
vf run projects/phim1/project.yaml --only prompts   # xuất veo_prompts.txt (dùng với Flow ngay hôm nay)
```

## VF Studio làm được gì
**Truyện audio (trọn gói):** dán chữ hoặc mở `.txt`/`.docx`, thêm – sửa – xoá từng chương, chọn chương cho mỗi video → vai và giọng (Qwen3 đoán vai, bạn sửa) → thu, nghe, thu lại → hình (một màu, ảnh, clip, FLUX vẽ từng chương)
và nhạc (file của bạn hoặc Stable Audio) → xem thử 1 phút → xuất cả truyện, vài chương, hoặc chia tập → đo chất lượng, soạn nội dung YouTube, chốt bản.
Mỗi lần xuất là một file mới trong `projects/<truyện>/ban_xuat/`. Bản chốt khoá truyện; muốn sửa tiếp thì tạo bản sao.
**Làm nhanh:** ở bước Giọng, một nút để thu theo lô, nghe kiểm rồi xuất luôn với một ảnh nền hoặc một màu, không vẽ ảnh AI; còn câu khớp thấp thì dừng để bạn nghe.

**Phim tư liệu (trọn gói):** kịch bản và phòng thu → **Hình**: thêm phim, ảnh từ máy, tải YouTube, hoặc dùng mẫu đồ hoạ; bấm vào một từ để đổi hình đúng lúc từ đó được đọc
→ **Nhạc & chữ**: nhạc và thẻ theo chương; bấm vào một từ để hiện ngày, chữ lớn, tiếng động → **Xuất**: xem thử 540p, bản đầy đủ 1080p, cả phim hoặc vài chương → đo, bấm vào chỗ chưa đạt để xem, chốt.
Sửa lời làm mất từ đã gắn thì cảnh hiện "Gắn lại". File nguồn bị chuyển hoặc xoá thì bấm vào nguồn, chọn lại file; các cảnh giữ nguyên. Phim làm bằng script riêng (có `cong_cu/kich_hinh.py`): mở bước Hình, bấm "Chuyển sang VF Studio"; phim cũ giữ nguyên.
Tải YouTube cần `yt-dlp`; quyền dùng video do bạn tự bảo đảm.

Lớp đồ hoạ riêng: đặt `do_hoa/mau.js` (`const CANH = {ten: (l, k) => html}`, l là giây từ đầu cảnh, k("cụm từ") là giây cụm từ được đọc) và `do_hoa/mau.css` trong thư mục phim.
Mọi thứ nằm trong `phim.json` (cấu trúc: đầu file `vf/footage/phim.py`), nên cũng sửa và dựng được bằng lệnh:
```bash
vf footage moc projects/<phim>            # độ dài, số cảnh, chỗ cần sửa (chưa dựng hình)
vf run projects/<phim>/project.yaml       # ra ban_xuat/v1_….mp4, có đo chất lượng
vf footage nhap projects/<phim cũ> projects/<phim mới>   # nạp phim làm bằng cong_cu/kich_hinh.py, không sửa phim cũ
```
`vf run` / `vf agents run` dùng lượt thu đã chọn trong VF Studio khi mọi câu của truyện đã thu.

**Docu, motion, puppet:** bấm "+ Loại khác". Mỗi dự án có các mục: Dựng phim (ảnh mẫu, clip từng cảnh, đội agent), Nội dung (sửa thẳng `scenes.json`, `motion.json`, `script.txt`…,
máy kiểm cú pháp khi lưu), Cấu hình (giữ nguyên ghi chú trong `project.yaml`), Giọng AI Studio, Kiểm tra & đăng. Với docu, bạn duyệt hoặc trả về ngay trên trang; đội agent làm tiếp sau đó.

**Kho tư liệu** (`projects/_kho/`): mọi giọng, nhạc, ảnh, cảnh và bản phim máy tạo ra được ghi vào `kho.db` (SQLite), file nằm cạnh đó.
Phim nào cần thứ đã có thì lấy ra dùng, không tạo lại. Trang Kho tư liệu cho tìm không dấu, xem, nghe và đưa vào phim khác. Kho thay cho `.vfcache` trong từng dự án:
tư liệu cũ được nhận vào kho một lần bằng liên kết cứng, thư mục `.vfcache` cũ vẫn còn nguyên. Muốn chuyển hoặc sao lưu, chép cả thư mục `_kho`.
Mỗi lần `vf run` hoặc `vf agents run` dựng xong, phim được giữ thành `ban_xuat/v<N>_….mp4`; `out/` chỉ là chỗ làm việc.

Nhật ký các việc nặng: `projects/_studio/tien_trinh.log`. Thiết kế: `docs/superpowers/specs/2026-12-28-vf-studio-ui-design.md`.

## Cấu trúc
```
vf/
├─ config.py              project.yaml schema (pydantic) + merge preset
├─ cli.py                 vf run | init | info
├─ core/
│  ├─ kho.py              kho tư liệu: SQLite + file, dùng chung mọi phim
│  ├─ ffmpeg.py           wrapper ffmpeg/ffprobe
│  ├─ tts/                interface + registry + service (song song, cache, QC, retry)
│  │  └─ providers/       dummy (test) · gemini · edge   ← thêm engine = thêm 1 file
│  ├─ qc.py               kiểm tra độ dài/ký tự, khoảng lặng, cao độ giọng (F0)
│  ├─ audio.py            ghép streaming (an toàn cho 5h), nhạc nền crossfade, sidechain ducking, loudnorm
│  ├─ subs.py             SRT/ASS, tách câu dài, chống chồng, chữ tiêu đề gắn cảnh + fade
│  ├─ publish.py          chương YouTube, mô tả, thẻ → youtube_metadata.json
│  └─ video/              normalize, ken burns, loop stream-copy, xfade chain, mux, burn, watermark
├─ ui/                    VF Studio: server.py, jobs.py (hàng đợi), worker.py (tiến trình GPU), static/ (trang web)
├─ voice/                 kho giọng, thu nhiều lượt, chấm bằng Whisper
├─ footage/               phim tư liệu: mốc giờ, hình, chữ, trộn tiếng, xuất
├─ panel.py               bảng điều khiển docu, motion, puppet
├─ story/                 ingest (chương/đoạn/thẻ [Vai]) · pipeline · presets/*.yaml
└─ docu/                  schema (scenes.json + bible) · clips (file | veo) · pipeline
```

## Điểm cắm engine (chốt sau)
| Điểm cắm | Interface | Hiện có | Dự kiến |
|---|---|---|---|
| TTS | `core/tts/base.py: TTSProvider.synthesize()` | dummy, gemini, edge | vbee, fpt.ai, viXTTS/F5 (local GPU) |
| Clip | `docu/clips.py: ClipProvider.get()` | file (Flow export), veo (stub) | Veo API (Gemini/Vertex) |
| LLM (gán vai, dịch EN, kịch bản) | – | – | `core/llm/` (Gemini/Claude) |
| ASR QC | `core/qc.py` | đo F0 / khoảng lặng | faster-whisper kiểm ngôn ngữ/giọng |
| Upload | `core/publish.py` | metadata JSON | YouTube Data API |

## Bài học ĐKNT đã đưa vào code
- Chuyển cảnh mặc định bằng **xfade** (không chèn hình tĩnh).
- Cảnh có thoại lồng tiếng → **tắt toàn bộ tiếng gốc của cảnh** (`replace_dialog_audio`).
- Chữ tiêu đề **gắn với cảnh**, không đè sang cảnh sau, có `\fad`.
- Nhạc nền **tự hạ âm lượng khi có giọng** (sidechain), không có khoảng lặng.
- Watermark kênh **nung sẵn vào clip nền ngắn** → video 5h không phải mã hóa lại.
- Prompt Veo ghép từ **bible** (nhân vật/bối cảnh/"giọng Bắc") → nhất quán giữa các cảnh.

## Chế độ đa agent (`vf agents`)

```
                 ┌──────────────── ORCHESTRATOR (điều phối) ────────────────┐
                 │ giao việc theo DAG · chấm tiêu chí · gửi yêu cầu làm lại │
                 │ (về chính agent hoặc agent phía trước) · dừng chờ người  │
                 └───────────────────────────────────────────────────────────┘
 story: ingest → text_prep → [casting] → voice ⇄ voice_qc → music → editor ⇄ video_qc → publisher
 docu : research → script → translate → clips(⏸ Flow) → docu_editor ⇄ video_qc
 reviewer (LLM Qwen3) chấm các tiêu chí dạng rubric cho mọi agent
```

| Loại tiêu chí | Ai chấm | Ví dụ |
|---|---|---|
| `auto` | code Python trên metrics | tỉ lệ câu lỗi ≤ 2%, -16 ± 1.5 LUFS, không lặng > 4 s |
| `reviewer` | Qwen3 qua Ollama | "chỉ dùng dữ kiện trong factsheet", "thoại từ ngữ miền Bắc" |
| `human` | bạn | duyệt factsheet, kịch bản, clip, bản cuối |

- Tiêu chí có `rework="voice"` → khi `voice_qc` trượt, điều phối gửi **danh sách câu lỗi** về agent `voice` để đọc lại đúng các câu đó.
- Mỗi task có `max_attempts`; hết lượt → `failed`, ghi lý do vào `out/agent_log.jsonl`.
- Một model GPU tại một thời điểm (`core/gpu.py`); LLM được cache theo prompt → chạy lại/tiếp tục không tốn GPU, kết quả giống hệt.
- Sửa ngưỡng/tiêu chí tại `vf/agents/teams.py`.

```bash
ollama pull qwen3:8b
vf agents list
vf agents run projects/truyen1/project.yaml           # dừng ở cổng duyệt → xem out/pending_approval.json
vf agents approve projects/truyen1/project.yaml       # hoặc: vf agents reject ... --note "tiêu đề quá giật"
vf agents run projects/truyen1/project.yaml           # chạy lại (cache) và đi tiếp
```

## Engine local (miễn phí) – nhạc & ảnh
- `music.generator: stableaudio` (Stable Audio 3 Small-Music, ~2,4 GB VRAM, tối đa 120 giây/bản; cần chấp nhận điều khoản trên Hugging Face) hoặc `acestep` → agent `music` tự tạo nhạc theo `music.mood` (story, calm, horror, kids, hopeful, vietnamese…) cache theo prompt.
- `story.image_engine: flux2klein` (FLUX.2-klein-4B Q8, Apache-2.0) hoặc `flux` → agent `illustrator` (Qwen3 viết prompt từng chương, FLUX vẽ) → `editor` dựng Ken Burns theo từng chương.
- Cài đặt: `bash scripts/setup_local.sh`, rồi `conda activate video-factory` · Đo máy: `python scripts/bench.py` → gửi `bench_report.json`.

## Claude Code làm tổng đạo diễn / tổng biên tập
```bash
cd ~/Desktop/video-factory && bash scripts/install_claude_config.sh   # chép claude-config/ → .claude/ (1 lần)
claude                                          # mở Claude Code trong repo (đọc CLAUDE.md)
/review-run projects/truyen1/project.yaml      # chạy → đóng gói bằng chứng → subagent chấm → approve/reject → lặp
```
- `CLAUDE.md`: lệnh + tiêu chuẩn kênh. `.claude/agents/`: `fact-checker`, `script-editor`, `visual-qa`, `publish-editor`.
- `vf review pack <project>` tạo `out/review/` (REVIEW.md, contact sheet có mốc thời gian, loudness, khoảng lặng, ASR so với kịch bản).
- `.claude/settings.json` chỉ cho phép chạy `vf …`, ffprobe/ffmpeg trích khung, pytest, git đọc; chặn `rm`, `git push`, `curl`.
- Claude **không** tự duyệt bản cuối và clip Flow, **không** đăng YouTube – các bước đó hỏi bạn.

## Skill hoạt hình
```bash
bash scripts/install_animation_skills.sh          # cài vào .claude/skills/ của repo
```
| Skill | Khổ | Dùng cho |
|---|---|---|
| `/phim-su-2d` | 16:9, 1–10 phút | phim lịch sử nhân vật 2D (`vf puppet`) |
| `/stick-figure`, `/zach-d-films` | 9:16, 30–45 giây | giải thích "vì sao", "nếu… thì" có giọng đọc |
| `/vox`, `/graph`, `/kurzgesagt` | 9:16, vài giây, không tiếng | cảnh bản đồ giấy, biểu đồ, vũ trụ để chèn vào phim |

Mười skill còn lại nằm ở `third_party/claude-animation-skills/skills-unused/`. Nguồn và giấy phép: `third_party/README.md`.

## /gen-video – video đồ hoạ chuyển động từ một chủ đề
```bash
vf motion styles                                   # edu-navy, whiteboard, paper-cutout, cinematic-dark, compare-split
vf motion new projects/qtks --style edu-navy       # sửa motion.json (docs/MOTION_SCHEMA.md)
vf motion stills projects/qtks/project.yaml        # xem nhanh 1 khung/cảnh
vf motion worlds                                   # bối cảnh 3D cho cảnh scene3d (mẫu: vf motion new <dir> --template 3d)
vf run projects/qtks/project.yaml                  # dựng MP4 1080p30 + SRT + metadata
# hoặc trong Claude Code:  /gen-video "Giới thiệu ngành Quản trị Khách sạn – ĐH Điện lực" --style edu-navy --len 75
```
Giọng đọc: `tts.narrator.provider` nhận một engine hoặc chuỗi dự phòng – `gemini` (key miễn phí AI Studio, tự giãn nhịp theo quota),
`aistudio` (file tạo trên trang AI Studio → `tts_inbox/<id>.wav`, `vf tts requests|import`), `vieneu`, `edge`, ví dụ `"gemini,vieneu"`.
