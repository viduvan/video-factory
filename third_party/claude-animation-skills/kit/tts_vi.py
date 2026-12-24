#!/usr/bin/env python3
"""Northern Vietnamese voice-over from script.json (a list of sentences) with the local VieNeu engine of video-factory.

    tts_vi.py [voice]      run it in the reel's folder; writes audio/vo_vi.wav and audio/lines.json
"""
import json
import sys
from pathlib import Path

from vf.config import TTSCfg, VoiceCfg
from vf.core.audio import assemble
from vf.core.cache import Cache
from vf.core.ffmpeg import run
from vf.core.textnorm import normalize_vi
from vf.core.tts import Line, TTSService

voice = sys.argv[1] if len(sys.argv) > 1 else 'Thiện Minh'
script = json.loads(Path('script.json').read_text(encoding='utf-8'))
Path('audio').mkdir(exist_ok=True)
cfg = TTSCfg(narrator=VoiceCfg(provider='vieneu', voice=voice))
lines = [Line(f'v{i:02d}', normalize_vi(s), pause_after=0.3 if s.rstrip().endswith(('?', '!')) else 0.18) for i, s in enumerate(script)]
cues = assemble(TTSService(cfg, Cache(Path('.vfcache'))).render_all(lines), Path('audio/_vi.wav'), lead_in=0.02, tail=0.1)
run(['-i', 'audio/_vi.wav', '-ac', 1, '-ar', 44100, 'audio/vo_vi.wav'])
Path('audio/_vi.wav').unlink()
Path('audio/lines.json').write_text(json.dumps([{'i': i, 'text': s, 'start': round(c.start, 3), 'dur': round(c.end - c.start, 3)}
                                                for i, (s, c) in enumerate(zip(script, cues))], ensure_ascii=False, indent=1), encoding='utf-8')
print(f'{voice}: {cues[-1].end:.1f}s -> audio/vo_vi.wav')
