# -*- coding: utf-8 -*-
r"""동영상 자막 굽기 (2026-12-18, mechassault-kr-patch/tools/movsub.py 바탕)
  data/movie_ko.tsv(문장 번호 → 한글) + work/movie/sent_en.tsv(문장 시각) → work/movie/subs/<이름>.ass
  → 자막 구운 AVI(+소리 트랙 0) → RAD Binkc /V100 → Binkmix 로 트랙 1~5 붙임(원본 ID·율 그대로) → work/movie/out/<이름>.bik
  · 원본 = work/movie/src/<이름>.bik (커리어·피키 장면 = 소리 6트랙 en fr de it es ja, 보너스 1트랙)
  · 검사: 프레임 ±2 · 해상도 · 트랙 (율, 깃발, ID) 같아야 함
  ⛔ RAD: Git Bash 는 /V100 을 경로로 바꿈 → subprocess 목록으로 / 출력은 .bik / 창이 안 닫힘 → 크기 안정이면 끝으로 보고 죽임
  python tools/movsub.py [이름…]   (ass 만: --ass)"""
import os, re, shutil, struct, subprocess, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FF = r'C:\claude\utils\ffmpeg-9.0.1-essentials_build\bin\ffmpeg.exe'
RAD = r'C:\Program Files (x86)\RADVideo\radvideo64.exe'
FONT = r'C:\Windows\Fonts\malgunbd.ttf'
BASE = os.path.join(ROOT, 'work', 'movie'); SUBS = os.path.join(BASE, 'subs')
# 디스크 안 경로(build.py 가 씀)
MOVIES = {('Paris_0%d' % i): 'Data\\Shared\\Wmv\\60\\Paris\\0%d.bik' % i for i in range(1, 9)}
MOVIES.update({('Washington_0%d' % i): 'Data\\Shared\\Wmv\\60\\Washington\\0%d.bik' % i for i in range(1, 9)})
MOVIES.update({('Washington_scene%d' % i): 'Data\\Shared\\Wmv\\60\\Washington\\scene%d.bik' % i for i in range(1, 5)})
MOVIES['bonus'] = 'Data\\Shared\\Wmv\\60\\bonus.bik'
PUNCT_SP = re.compile(r'([,.!?;:…~)\]」』])[ \u3000]+')


def info(p):
    d = open(p, 'rb').read(0x100); fr, lf = struct.unpack_from('<II', d, 8); w, h, num, den, fl, ntr = struct.unpack_from('<6I', d, 20)
    q = 44 + 4 * ntr; rf = [struct.unpack_from('<HH', d, q + 4 * i) for i in range(ntr)]; ids = struct.unpack_from('<%dI' % ntr, d, q + 4 * ntr)
    return dict(frames=fr, maxf=lf, w=w, h=h, fps=num / den, ntr=ntr, tracks=list(zip([r for r, f in rf], [f for r, f in rf], ids)))


def cues(name):
    """[(시작, 끝, 한글)] — 문장 시각은 낱말 시각(asr.json) 바탕 sent_en.tsv"""
    S = {}
    for l in open(os.path.join(BASE, 'sent_en.tsv'), encoding='utf-8'):
        i, n, a, b, e = l.rstrip('\n').split('\t'); S[int(i)] = (n, float(a), float(b), e)
    out = []
    for l in open(os.path.join(ROOT, 'data', 'movie_ko.tsv'), encoding='utf-8'):
        if l.startswith('#') or not l.strip(): continue
        ids, t = l.rstrip('\n').split('\t')
        a, b = (int(x) for x in ids.split('-')) if '-' in ids else (int(ids), int(ids))
        if S[a][0] != name: continue
        assert S[b][0] == name, ids
        st, en = S[a][1], S[b][2]
        parts = [p.strip() for p in t.split('|')]
        tot = sum(len(p) for p in parts); cur = st
        for k, p in enumerate(parts):
            nx = en if k == len(parts) - 1 else cur + (en - st) * len(p) / tot
            out.append([cur, nx, p]); cur = nx
    out.sort()
    for k, c in enumerate(out):                       # 끝 +0.5초(다음 자막 앞까지), 최소 1.2초
        nxt = out[k + 1][0] if k + 1 < len(out) else 1e9
        c[1] = min(max(c[1] + 0.5, c[0] + 1.2), nxt - 0.05) if nxt - 0.05 > c[1] else c[1]
    return out


def strip(t):
    t = re.sub(r'\.{3,}', '…', t)
    return PUNCT_SP.sub(r'\1', t)


def ass(name):
    def ts(t): return '%d:%02d:%05.2f' % (t // 3600, t % 3600 // 60, t % 60)
    L = []
    for a, b, t in cues(name):
        t = strip(t)
        t = re.sub(r'([,.!?:;])(?=[^\s,.!?:;…»\\])', r'{\\fsp4}\1{\\fsp0}', t)   # 부호 오른쪽 여백(줄 끝·연속 부호 앞은 안 줌)
        L.append('Dialogue: 0,%s,%s,K,,0,0,0,,%s' % (ts(a), ts(b), t))
    head = ('[Script Info]\nScriptType: v4.00+\nPlayResX: 640\nPlayResY: 480\nWrapStyle: 0\n\n[V4+ Styles]\n'
            'Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n'
            'Style: K,Malgun Gothic,24,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,2,1,2,30,30,26,1\n\n'
            '[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n')
    os.makedirs(SUBS, exist_ok=True)
    open(os.path.join(SUBS, name + '.ass'), 'w', encoding='utf-8-sig').write(head + '\n'.join(L) + '\n'); return len(L)


def rad(args, out, settle=4):
    if os.path.exists(out): os.remove(out)
    p = subprocess.Popen([RAD] + args)
    for _ in range(900):
        if os.path.exists(out) and os.path.getsize(out) > 0: break
        time.sleep(1)
    else:
        p.kill(); raise SystemExit('⛔ RAD 가 출력을 안 만듦: %r' % args)
    last, still = -1, 0
    while still < settle:
        time.sleep(3); cur = os.path.getsize(out); still = still + 1 if cur == last else 0; last = cur
    p.kill(); time.sleep(1)


def burn(name):
    src = os.path.join(BASE, 'src', name + '.bik'); I = info(src)
    tmp = os.path.join(BASE, 'tmp'); out = os.path.join(BASE, 'out')
    for d in (tmp, out, SUBS): os.makedirs(d, exist_ok=True)
    if not os.path.exists(os.path.join(SUBS, 'malgunbd.ttf')): shutil.copy(FONT, SUBS)
    n = ass(name); dur = I['frames'] / I['fps']
    rate = int(os.path.getsize(src) / dur * (0.85 if I['ntr'] > 1 else 1.0))   # 6트랙은 소리 몫 빼고
    r0 = I['tracks'][0][0]
    avi = os.path.join(tmp, name + '.avi')
    subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-y', '-i', src, '-vf', "subtitles=%s.ass:fontsdir=." % name,
                    '-c:v', 'rawvideo', '-pix_fmt', 'bgr24', '-frames:v', str(I['frames']), '-map', '0:v', '-map', '0:a:0',
                    '-c:a', 'pcm_s16le', '-ar', str(r0), '-ac', '2', avi], cwd=SUBS, check=True)
    for k in range(1, I['ntr']):
        r, fl, _ = I['tracks'][k]
        subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-y', '-i', src, '-map', '0:a:%d' % k, '-c:a', 'pcm_s16le', '-ar', str(r),
                        '-ac', '2' if fl & 0x2000 else '1', os.path.join(tmp, '%s_a%d.wav' % (name, k))], check=True)
    cur = os.path.join(tmp, name + '_t0.bik')
    rad(['Binkc', avi, cur, '/V100', '/D%d' % rate, '/M2.0', '/K30', '/T%d' % I['tracks'][0][2], '/R%d' % r0, '/B16', '/C2', '/L4', '/#'], cur,
        settle=6 if dur > 200 else 4)
    for k in range(1, I['ntr']):
        nxt = os.path.join(tmp, '%s_t%d.bik' % (name, k))
        rad(['Binkmix', cur, os.path.join(tmp, '%s_a%d.wav' % (name, k)), nxt, '/T%d' % I['tracks'][k][2], '/L4', '/#'], nxt, settle=3)
        os.remove(cur); cur = nxt
    dst = os.path.join(out, name + '.bik'); shutil.move(cur, dst)
    O = info(dst); ok = abs(O['frames'] - I['frames']) <= 2 and (O['w'], O['h']) == (I['w'], I['h']) and O['tracks'] == I['tracks']
    print('%-18s 자막 %3d개 · %d→%d 프레임 · 트랙 %s · %.1f→%.1f MB · %s' % (name, n, I['frames'], O['frames'], O['tracks'] == I['tracks'],
          os.path.getsize(src) / 1e6, os.path.getsize(dst) / 1e6, '✅' if ok else '⛔'), flush=True)
    if not ok: print('  원본', I, '\n  새것', O, flush=True)
    for f in os.listdir(tmp):
        if f.startswith(name + '.') or f.startswith(name + '_'): os.remove(os.path.join(tmp, f))
    return ok


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    names = [a for a in sys.argv[1:] if not a.startswith('--')] or list(MOVIES)
    if '--ass' in sys.argv:
        for n in names: print(n, ass(n))
    else:
        bad = [n for n in names if not burn(n)]
        print('⛔ 실패:', bad) if bad else print('✅ 전부', len(names), '편')
