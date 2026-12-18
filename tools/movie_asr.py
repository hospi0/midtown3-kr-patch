# -*- coding: utf-8 -*-
r"""동영상(Bink) 영어 음성 받아쓰기(2026-12-17, 블러드 오멘 movie_asr.py 옮김)
ffmpeg binkaudio(0번 소리 트랙 = 영어, 6트랙 영상 언어 판별: en fr de it es ja) → 44.1 kHz 스테레오 → demucs htdemucs 목소리 → large-v3(구간·낱말 시각)
  → work/movie/asr.json {이름: [[시작, 끝, 영문, 낱말들], …]}
  C:/claude/utils/whisper-venv/Scripts/python.exe tools/movie_asr.py [이름…]"""
import os, sys, glob, json, subprocess
import numpy as np, torch
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FF = r'C:/claude/utils/ffmpeg-9.0.1-essentials_build/bin/ffmpeg.exe'
from demucs.pretrained import get_model
from demucs.apply import apply_model
from faster_whisper import WhisperModel
PROMPT = ('Midtown Madness 3. Paris, Washington D.C., Mathilda, Angelina, Michael Tortellini, Stefano, Mr. Pickie, Fluffy, '
          'Mrs. VeryWealthy, Dieter Kleinmann, Sven, Olle, Inga, Hot Shot Producer, Georgetown, Champs-Elysees, inspector, Bonjour.')
def pcm(path, rate, ch):
    p = subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-i', path, '-map', '0:a:0', '-ac', str(ch), '-ar', str(rate),
                        '-f', 's16le', '-'], stdout=subprocess.PIPE)
    return np.frombuffer(p.stdout, '<i2').astype(np.float32) / 32768
def main(names):
    dev = 'cuda' if torch.cuda.is_available() else 'cpu'
    dm = get_model('htdemucs'); dm.eval()
    wm = WhisperModel('large-v3', device='cuda', compute_type='float16')
    od = os.path.join(ROOT, 'work', 'movie'); out = os.path.join(od, 'asr.json')
    res = json.load(open(out, encoding='utf-8')) if os.path.exists(out) else {}
    for p in sorted(glob.glob(os.path.join(od, 'src', '*.bik')), key=os.path.getsize):
        n = os.path.basename(p)[:-4]
        if (names and n not in names) or n in res: continue
        st = pcm(p, 44100, 2).reshape(-1, 2).T
        x = torch.from_numpy(st.copy())[None]
        with torch.no_grad(): s = apply_model(dm, x, device=dev, progress=False, segment=7.8)[0].cpu()
        v = s[dm.sources.index('vocals')].mean(0).numpy()
        np.save(os.path.join(od, n + '_vocals.npy'), v.astype(np.float32))
        t = np.arange(int(len(v) * 16000 / 44100)) * 44100 / 16000
        v16 = np.interp(t, np.arange(len(v)), v).astype(np.float32)
        seg, _ = wm.transcribe(v16, language='en', beam_size=5, initial_prompt=PROMPT, vad_filter=True, word_timestamps=True)
        res[n] = [[round(sg.start, 2), round(sg.end, 2), sg.text.strip(), [[w.word, round(w.start, 2), round(w.end, 2)] for w in (sg.words or [])]] for sg in seg]
        json.dump(res, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
        print(n, round(len(v) / 44100, 1), '초', len(res[n]), '구간 |', ' / '.join(r[2] for r in res[n])[:160], flush=True)
if __name__ == '__main__':
    main(sys.argv[1:])
