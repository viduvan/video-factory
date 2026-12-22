"""Đo nhanh từng engine local trên máy: thời gian, hệ số thời gian thực (RTF), VRAM đỉnh, RAM đỉnh.
Chạy: python scripts/bench.py [--only tts,llm,img,music,asr]  → in bảng và ghi bench_report.json"""
from __future__ import annotations
import argparse, json, subprocess, sys, threading, time, traceback
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
OUT = Path("bench_out"); OUT.mkdir(exist_ok=True)
TEXT = ("Ngày xưa, ở một ngôi làng nhỏ bên bờ sông Hồng, có một cậu bé tên là An. Mỗi sáng, An dậy thật sớm để giúp mẹ gánh nước. "
        "Con sông chảy hiền hòa, ánh nắng trải vàng trên mặt nước, và cậu thường ngồi trên bến, nhìn những con thuyền xuôi ngược.")


def ram_used_mb():
    m = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo")}
    return (m["MemTotal"] - m["MemAvailable"]) // 1024


class VRAM:
    """Peak VRAM and system RAM in use on the whole machine (other apps included)."""
    def __init__(self): self.peak = self.ram = 0; self._go = True
    def __enter__(self):
        def poll():
            while self._go:
                try:
                    v = int(subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"]).split()[0])
                    self.peak = max(self.peak, v)
                except Exception:
                    pass
                self.ram = max(self.ram, ram_used_mb())
                time.sleep(0.5)
        self.t = threading.Thread(target=poll, daemon=True); self.t.start(); return self
    def __exit__(self, *a): self._go = False; self.t.join(1)


def dur(p): return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]))


def b_tts():
    from vf.core.tts import get_provider, TTSRequest
    prov = get_provider("vieneu"); out = OUT / "tts.wav"
    prov.synthesize(TTSRequest("Xin chào.", "default"), OUT / "warm.wav")     # load model
    t = time.time(); prov.synthesize(TTSRequest(TEXT, "default"), out); el = time.time() - t
    return {"seconds": round(el, 2), "audio_s": round(dur(out), 2), "rtf": round(el / dur(out), 3), "file": str(out)}


def b_llm():
    from vf.core.llm import OllamaLLM
    llm = OllamaLLM(keep_alive="5m"); llm.chat("Bạn là trợ lý.", "Chào", False)
    t = time.time()
    r = llm.chat_json("Bạn là biên tập viên YouTube. Trả về JSON {\"title\":\"...\",\"tags\":[\"...\"]}.", "Truyện: " + TEXT)
    el = time.time() - t; llm.unload()
    return {"seconds": round(el, 2), "title": r.get("title"), "tags": r.get("tags")}


def b_img():
    from vf.core.gen import gen_image
    gen_image("warm up", OUT / "warm.png", 512, 512, "flux2klein")
    t = time.time(); gen_image("a quiet Vietnamese riverside village at dawn, cinematic digital painting, no text", OUT / "img.png", 1344, 768, "flux2klein")
    return {"seconds": round(time.time() - t, 2), "file": str(OUT / "img.png")}


def b_music():
    from vf.core.gen import gen_music, MOOD_PROMPTS
    t = time.time(); out = gen_music(MOOD_PROMPTS["story"], 30, OUT / "music.wav", "stableaudio")
    el = time.time() - t
    return {"seconds": round(el, 2), "audio_s": round(dur(out), 2), "rtf": round(el / dur(out), 3), "file": str(out)}


def b_asr():
    from vf.core.asr import load_whisper
    src = OUT / "tts.wav"
    if not src.exists():
        return {"skip": "run tts first"}
    m = load_whisper()
    t = time.time(); segs, _ = m.transcribe(str(src), language="vi"); txt = " ".join(s.text for s in segs)
    import difflib
    return {"seconds": round(time.time() - t, 2), "similarity": round(difflib.SequenceMatcher(None, TEXT.lower(), txt.lower()).ratio(), 3)}


TESTS = {"tts": b_tts, "llm": b_llm, "img": b_img, "music": b_music, "asr": b_asr}
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--only", default=",".join(TESTS)); a = ap.parse_args()
    rep = {}
    for k in a.only.split(","):
        print(f"== {k} ...", flush=True)
        try:
            with VRAM() as vr:
                r = TESTS[k]()
            r["vram_peak_mb"], r["ram_peak_mb"] = vr.peak, vr.ram
        except Exception as e:
            r = {"error": f"{type(e).__name__}: {e}", "trace": traceback.format_exc()[-600:]}
        rep[k] = r; print(json.dumps(r, ensure_ascii=False))
    Path("bench_report.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n| engine | thời gian (s) | RTF | VRAM đỉnh (MB) | RAM đỉnh (MB) | ghi chú |\n|---|---|---|---|---|---|")
    for k, r in rep.items():
        print(f"| {k} | {r.get('seconds','-')} | {r.get('rtf','-')} | {r.get('vram_peak_mb','-')} | {r.get('ram_peak_mb','-')} | {r.get('error') or r.get('similarity') or r.get('title') or ''} |")
    print("\nGửi file bench_report.json cho Claude để chỉnh ngưỡng/cấu hình.")
