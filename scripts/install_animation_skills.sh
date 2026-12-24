#!/usr/bin/env bash
# Cài skill hoạt hình vào .claude/skills/ của repo này (không đụng tới ~/.claude). Chạy lại được.
#   bash scripts/install_animation_skills.sh
# Bật thêm skill trong third_party/claude-animation-skills/skills-unused/: chuyển thư mục sang skills/ rồi chạy lại.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PACK="$ROOT/third_party/claude-animation-skills"; KIT="$PACK/kit"; DEST="$ROOT/.claude/skills"
PY="${VF_PYTHON:-$HOME/miniconda3/envs/video-factory/bin/python}"
mkdir -p "$DEST"
cp -r "$ROOT"/claude-config/skills/. "$DEST/"
for l in "$DEST"/*; do [ -L "$l" ] && [ ! -e "$l" ] && unlink "$l"; done      # skill đã chuyển sang skills-unused
for d in "$PACK"/skills/*/; do
  n="$(basename "$d")"
  if [ -e "$DEST/$n" ] && [ ! -L "$DEST/$n" ]; then echo "bỏ qua $n: đã có thư mục cùng tên"; continue; fi
  ln -sfn "../../third_party/claude-animation-skills/skills/$n" "$DEST/$n"
done
if [ ! -d "$KIT/node_modules/three" ] || [ ! -s "$KIT/vendor/gsap.min.js" ]; then bash "$KIT/setup.sh"; fi
# giọng và nhận dạng tiếng Việt dùng lại môi trường video-factory, không tải model tiếng Anh
[ -x "$KIT/.venv/bin/python" ] || "$PY" -m venv --system-site-packages --without-pip "$KIT/.venv"
echo "Skill đã cài:"; ls "$DEST"
