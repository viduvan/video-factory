#!/usr/bin/env bash
# Cài các engine local cho video-factory (GPU NVIDIA, ~16 GB VRAM) vào MỘT conda env "video-factory".
# Chạy lại được: phần đã có sẽ bỏ qua. uv chỉ dùng để cài gói nhanh vào conda env, không tạo venv.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
ENV="${VF_CONDA_ENV:-video-factory}"
for c in conda uv ollama; do command -v $c >/dev/null || { echo "Thiếu lệnh: $c"; exit 1; }; done
BIN="$(conda info --base)/envs/$ENV/bin"; PY="$BIN/python"

echo "== 1. Conda env $ENV"
[ -x "$PY" ] || conda create -y -n "$ENV" --override-channels -c conda-forge python=3.12 pip
uv pip install --python "$PY" --torch-backend=cu128 -e "$REPO[dev,qc,gemini]" \
  "vieneu[cuda]==3.9.0" "faster-whisper==1.2.1" "diffusers==0.37.1" "transformers==4.57.6" \
  gguf bitsandbytes accelerate sentencepiece protobuf einops einops-exts packaging safetensors tqdm soundfile
"$PY" -m playwright install chromium

echo "== 2. Stable Audio 3"
# --no-deps: gói này khai báo transformers>=5.8 / torch 2.7.1, xung đột với VieNeu; ta dùng chung bản của VieNeu.
uv pip install --python "$PY" --no-deps "git+https://github.com/Stability-AI/stable-audio-3.git@${VF_SA3_REF:-4007b6f2987bcb760626c2b4ae3e3541753984e9}"

echo "== 3. Tải model (~17 GB)"
"$BIN/hf" download unsloth/FLUX.2-klein-4B-GGUF flux-2-klein-4b-Q8_0.gguf
"$BIN/hf" download black-forest-labs/FLUX.2-klein-4B --include "text_encoder/*" "tokenizer/*" "vae/*" "scheduler/*" "transformer/config.json" "model_index.json"
"$BIN/hf" download mobiuslabsgmbh/faster-whisper-large-v3-turbo
"$BIN/hf" download stabilityai/stable-audio-3-small-music \
  || echo "   Chưa có quyền: chấp nhận điều khoản tại https://huggingface.co/stabilityai/stable-audio-3-small-music, dùng token loại Read rồi chạy lại."

echo "== 4. LLM: Qwen3 14B (cần 'ollama serve' đang chạy)"
ollama show qwen3:14b >/dev/null 2>&1 || ollama pull qwen3:14b

echo "== Xong. conda activate $ENV && python scripts/bench.py"
