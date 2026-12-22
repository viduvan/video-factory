# Cài engine local cho video-factory – Tiến độ

> **Dành cho agent tiếp nhận:** dùng `superpowers:executing-plans`, làm tiếp từ ô `- [ ]` đầu tiên. Trả lời bằng tiếng Việt.

**Trạng thái:** việc 1–4 đã xong ngày 22/12/2026, code **chưa commit**. Đang chờ người dùng: việc 5, 6, 7.

**Mục tiêu:** cài đủ engine local, dùng lại model đã có, xác nhận từng engine nạp được. **Chưa** chạy `scripts/bench.py` cho đến khi người dùng yêu cầu.

**Máy:** RTX A5000 Laptop 16 GB, driver 580; RAM 30 GB, không swap; Ubuntu 22.04; FFmpeg 4.4.2.

## Quyết định của người dùng
- Thay ACE-Step 1.5 → **Stable Audio 3 Small-Music**; thay FLUX.1-schnell → **FLUX.2-klein-4B Q8** (ít VRAM hơn).
- Chỉ dùng **một conda env** `video-factory` trong miniconda; venv ngoài đã xóa.
- Dùng lại Qwen3-14B có sẵn. Benchmark toàn bộ để sau.

## Đã xong
- [x] Conda env `video-factory`: Python 3.12.16, torch 2.8.0+cu128 (CUDA nhận GPU), transformers 4.57.6, diffusers 0.37.1, vieneu 3.9.0, faster-whisper 1.2.1, stable-audio-3 0.1.0, Playwright Chromium.
- [x] Model trong `~/.cache/huggingface`: FLUX.2-klein-4B (7,7G) + GGUF Q8 (4,1G), faster-whisper large-v3-turbo (1,6G), Stable Audio 3 Small-Music (3,3G). Token HF đang dùng: `video-factory` (đã có quyền Stable Audio 3).
- [x] Qwen3-14B có trong `/usr/share/ollama/.ollama/models`; Ollama đã chạy thử, nhận GPU và thấy model.
- [x] Code (**chưa commit**): engine `stableaudio`, `flux2klein` trong `vf/core/gen.py`; tên engine trong `vf/config.py`, `vf/agents/story_agents.py`, `vf/motion/pipeline.py`; `scripts/bench.py` (engine mới, RAM đỉnh); `scripts/setup_local.sh` (một conda env); `README.md`; `examples/history_demo/project.yaml`; `tests/test_gen_engines.py`.
- [x] Import mọi thư viện OK; `vf --help` OK.
- [x] Chạy `pytest` lần đầu: **24 đạt, 6 trượt**.

## Lỗi đã sửa: 6 test trượt, cùng một nguyên nhân
`FFmpegError: The following filters could not choose their formats: Parsed_sidechaincompress_2` tại `vf/core/audio.py:96`, hàm `mix()`.
Ảnh hưởng thật: mọi video có **giọng + nhạc nền** đều lỗi trên máy này. Hàm này không nằm trong phần code đã sửa ở phiên này.

| File | Test trượt |
|---|---|
| `test_agents.py` | `test_story_agents_e2e`, `test_story_with_generated_music_and_images`, `test_aistudio_inbox_flow` |
| `test_e2e.py` | `test_story_e2e` |
| `test_history.py` | `test_history_full_render` |
| `test_motion.py` | 1 test |

## Việc còn lại
- [x] **1. Sửa `mix()`.** Nguyên nhân: channel layout chưa chốt trước `sidechaincompress` (FFmpeg 4.4.2). Ép `aformat=channel_layouts=stereo` cho cả hai đầu vào. Test: `tests/test_audio_mix.py`.
- [x] **2. Chạy lại toàn bộ test.** Thêm `pythonpath` cho pytest trong `pyproject.toml` (lỗi `No module named 'tests'`). Whisper bị tắt trong test vì giọng `dummy` là tiếng sin.
- [x] **3. Bật Ollama** (chỉ nội bộ; service hệ thống đang đặt `0.0.0.0`, nên không dùng):
  ```bash
  OLLAMA_HOST=127.0.0.1:11434 OLLAMA_NOPRUNE=1 OLLAMA_MODELS=/usr/share/ollama/.ollama/models ollama serve
  ```
- [x] **4. Thử mỗi engine một mẫu ngắn.** Cả 5 engine chạy được. Thời gian gồm cả nạp model; VRAM là đỉnh của toàn máy:

  | Engine | Thời gian | VRAM đỉnh |
  |---|---|---|
  | VieNeu (câu 2,2 s) | 87 s | 2,7 GB |
  | Whisper large-v3-turbo | 4,5 s | chưa đo |
  | Stable Audio 3 (10 s nhạc) | 20 s | 3,2 GB |
  | FLUX.2-klein (512×512) | 50 s | 5,0 GB |
  | Qwen3-14B | 86 s | 10,2 GB |

  ASR từng hỏng vì hai lỗi: PyAV 19 (ghim `av<18`) và thiếu `libcublas` (nạp torch trước, xem `vf/core/asr.py`).
- [ ] **5. Người dùng nghe lại giọng** VieNeu, xác nhận giọng Bắc.
- [ ] **6. Chạy `python scripts/bench.py`**: chỉ khi người dùng yêu cầu.
- [ ] **7. Dọn dẹp, cần hỏi người dùng trước:** `~/ai` (mã nguồn stable-audio-3 và log cài đặt), cache `~/.cache/uv` (~10 GB, có thể chứa dữ liệu dự án khác).

## Rủi ro
- `stable-audio-3` khai báo transformers>=5.8, huggingface-hub>=1.7.1, torch 2.7.1; env dùng 4.57.6 / 0.36.2 / 2.8.0 (cài bằng `--no-deps`). Đã tạo được mẫu 10 giây; chưa thử bản 120 giây. Nếu lỗi: tạo thêm conda env riêng cho nhạc rồi đặt `VF_STABLEAUDIO_BIN`; cần hỏi người dùng vì trái với yêu cầu một env.
- `flux2klein` mới đo VRAM ở 512×512; chưa đo ở 1344×768 và chưa đo RAM.
- Nhạc Stable Audio 3 Small tối đa 120 giây/bản; giấy phép miễn phí khi doanh thu dưới 1 triệu USD/năm.
