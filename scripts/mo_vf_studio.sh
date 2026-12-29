#!/usr/bin/env bash
# Biểu tượng VF Studio gọi file này: mo_vf_studio.sh <python>. Mở được thì cửa sổ này là máy chủ; đóng cửa sổ là tắt.
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
"$1" -m vf.cli ui; ma=$?
if [ "$ma" -ne 0 ] && [ "$ma" -ne 130 ]; then
  echo; read -rp "VF Studio chưa mở được, xem lỗi ở trên. Nhấn Enter để đóng."
fi
