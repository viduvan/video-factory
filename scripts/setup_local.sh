#!/usr/bin/env bash
# Cài các engine local cho video-factory (GPU NVIDIA, ~16 GB VRAM). Chạy từng khối; khối nào lỗi thì đọc thông báo rồi chạy lại khối đó.
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== 1. video-factory + test"
pip install -e ".[dev,qc]"
pytest -q

echo "== 1b. Playwright Chromium (dựng video đồ hoạ /gen-video) + Gemini SDK"
pip install playwright google-genai && python -m playwright install chromium

echo "== 2. LLM: Ollama + Qwen3 14B"
command -v ollama >/dev/null || curl -fsSL https://ollama.com/install.sh | sh
ollama pull qwen3:14b

echo "== 3. PyTorch CUDA + diffusers (FLUX.1-schnell)"
python - <<'PY' || pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124
import torch; assert torch.cuda.is_available(); print("torch", torch.__version__, torch.cuda.get_device_name(0))
PY
pip install -U diffusers transformers accelerate sentencepiece protobuf
echo "   (FLUX.1-schnell tải ~24 GB lần đầu chạy; lưu ở ~/.cache/huggingface)"

mkdir -p ~/ai && cd ~/ai
echo "== 4. VieNeu-TTS (giọng đọc) – [Unverified] làm theo README của repo nếu lệnh dưới khác"
[ -d VieNeu-TTS ] || git clone https://github.com/pnnbao97/VieNeu-TTS.git
(cd VieNeu-TTS && pip install -e .)

echo "== 5. ACE-Step 1.5 (nhạc nền) – [Unverified] làm theo README của repo nếu lệnh dưới khác"
[ -d ACE-Step-1.5 ] || git clone https://github.com/ace-step/ACE-Step-1.5.git
(cd ACE-Step-1.5 && pip install -e .)
echo "   Nếu Python API khác v1, đặt VF_ACESTEP_CMD (xem vf/core/gen.py)."

echo "== Xong. Chạy: python scripts/bench.py"
