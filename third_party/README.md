# Mã của bên thứ ba

| Thư mục | Nguồn | Giấy phép | Trong git |
|---|---|---|---|
| `claude-animation-skills/` | [artemnovitckii/claude-animation-skills](https://github.com/artemnovitckii/claude-animation-skills), commit `e225238` | MIT; phông OFL | có |
| `2d-long-form/` | bộ skill người dùng cung cấp (xem `CREDITS.md` bên trong) | **không ghi rõ** | không, xem `.gitignore` |

Three.js 0.169.0 (MIT) dùng cho cảnh 3D của `/gen-video` nằm ở `vf/motion/vendor/three/`, kèm giấy phép.

## claude-animation-skills
- `skills/`: đang bật. `skills-unused/`: không hợp phim sử, vẫn giữ nguyên bản gốc. Muốn bật: chuyển thư mục sang `skills/`, chạy lại `bash scripts/install_animation_skills.sh`.
- Đã sửa so với bản gốc: phông tiếng Việt, giọng VieNeu, mốc từ Whisper, -16 LUFS, nhãn hai quần đảo trên bản đồ `/vox`, lỗi cài HyperFrames trên Linux (`ONNXRUNTIME_NODE_INSTALL_CUDA=skip`). Bỏ thư mục `docs/` (ảnh GIF giới thiệu).
- Quy tắc của kênh: `CHANNEL.md`.
- Khi cập nhật từ bản gốc phải làm lại các chỗ sửa này.

## 2d-long-form
Engine của `vf puppet` và skill `/phim-su-2d`. Không sửa file ở đây; phần Việt Nam nằm trong `vf/puppet/`. Đặt ở chỗ khác thì trỏ biến `VF_PUPPET_ENGINE`.
