#!/usr/bin/env python3
"""Word timings for a voiceover, worked out on your computer (Whisper, Vietnamese).
Run it with kit/.venv/bin/python (made by scripts/install_animation_skills.sh).

    words.py <voiceover.wav|mp3|m4a> [script.txt | script.json]

Prints one sentence per line as word@seconds and writes <voiceover name>.words.json next to it
(audio.m4a -> audio.words.json), a list of {"w", "s", "e"}.
With a script, the words are spelled as in the script; the timings still come from the audio.
"""
import difflib
import json
import os
import re
import subprocess
import sys
import unicodedata

import numpy as np

SR = 16000


def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-f', 'f32le', '-ac', '1', '-ar', str(SR), '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32)


def recognise(a):
    """[[word, start], ...] as heard, by the Whisper model of video-factory (Vietnamese)"""
    from vf.core.asr import load_whisper
    segs, _ = load_whisper().transcribe(a, language='vi', word_timestamps=True)
    return [[w.word.strip(), float(w.start)] for s in segs for w in s.words or [] if w.word.strip()]


def norm(w):
    """accent-free key, so a misheard tone still lines up"""
    w = unicodedata.normalize('NFD', w.lower().replace('đ', 'd'))
    return re.sub(r'[^a-z0-9]', '', w)


def follow_script(heard, script):
    """respell the heard words as the script has them, keeping the heard timings"""
    sw = script.split()
    sm = difflib.SequenceMatcher(a=[norm(w) for w in sw], b=[norm(w[0]) for w in heard], autojunk=False)
    start = [None] * len(sw)
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            start[blk.a + k] = heard[blk.b + k][1]
    for i in range(len(sw)):                           # words the recogniser missed: spread between neighbours
        if start[i] is None:
            lo = next((j for j in range(i - 1, -1, -1) if start[j] is not None), None)
            hi = next((j for j in range(i + 1, len(sw)) if start[j] is not None), None)
            if lo is not None and hi is not None:
                start[i] = start[lo] + (start[hi] - start[lo]) * (i - lo) / (hi - lo)
            else:
                start[i] = (start[lo] + .3) if lo is not None else 0.0
    return [[w, t] for w, t in zip(sw, start)]


def timings(path, script=None):
    a = load(path)
    words = recognise(a)
    if script:
        words = follow_script(words, script)
    dur = len(a) / SR
    out = []
    for i, (w, t) in enumerate(words):
        e = words[i + 1][1] if i + 1 < len(words) else dur
        out.append({'w': w, 's': round(t, 3), 'e': round(min(e, t + 1.2), 3)})
    return out


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    path = sys.argv[1]
    script = None
    if len(sys.argv) > 2:
        raw = open(sys.argv[2], encoding="utf-8").read()
        script = ' '.join(json.loads(raw)) if sys.argv[2].endswith('.json') else raw
    ws = timings(path, script)
    out = os.path.splitext(path)[0] + '.words.json'
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(ws, f, indent=0, ensure_ascii=False)
    line = []
    for w in ws:
        line.append(f"{w['w']}@{w['s']:.2f}")
        if w['w'].endswith(('.', '?', '!')):
            print(' '.join(line))
            line = []
    if line:
        print(' '.join(line))
    print(f'wrote {out}')


if __name__ == '__main__':
    main()
