# -*- coding: utf-8 -*-
r"""로딩 그림 한글 그리기(12-17): 빈 판(work/load/plate) + 글(제목·설명 = data/ko/mm3_ko.tsv, 힌트 = data/load_hints_ko.tsv)
배치(영어판 실측): 제목 (53,39) 기울인 굵은 흰 글자 · «꿀팁:» (422,64) · 힌트 = 별 중심 −8 부터 x 421~594, 줄 18 · 설명 (64,336) 폭 312, 줄 18, 최대 5줄
글자 = 맑은 고딕 볼드(4배 표본 AA) + 오른쪽 아래 그림자 · 부호 뒤 공백 삭제(전역 규칙)
python tools/load_render.py [이름…] → work/load/ko/<이름>.png (넘침은 경고 목록)"""
import os, sys, re, json, glob, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = lambda *p: os.path.join(ROOT, 'work', 'load', *p)
TTF = 'C:/Windows/Fonts/malgunbd.ttf'
SS = 4
PUNCT = ',.!?:;…'
def squeeze(t): return re.sub(r'([,.!?:;…])[ 　](?![ 　])', r'\1', t.replace('...', '…'))
def tsv(p, k=0, v=3): return {r[k]: r[v] for r in (l.split('\t') for l in open(os.path.join(ROOT, p), encoding='utf-8').read().splitlines()[1:]) if len(r) > v}
KO = tsv('data/ko/mm3_ko.tsv'); EN = tsv('data/en_master.tsv', 0, 2)
HK = tsv('data/load_hints_ko.tsv'); HE = tsv('data/load_hints_ko.tsv', 1, 0)        # 영문 → id
HINTS = {}
for l in open(os.path.join(ROOT, 'data', 'load_hints_en.tsv'), encoding='utf-8').read().splitlines()[1:]:
    n, i, e = l.split('\t'); HINTS.setdefault(n, []).append(HK[HE[e]])
MATCH = json.load(open(W('match.json'), encoding='utf-8'))
FIX = {'MultiPlayer_Paris_Checkpoint_Loading07': {'title': 'L2_0076'}, 'Paris_Checkpoint_Loading07': {'title': 'L2_0076'},
       'MultiPlayer_Check': {'title': 'L1_0024'}}
SPECIAL_DESC = {'Paris_Career_05_Loading00': HK['X001']}
class Font:
    def __init__(s, px, shear=0.0): s.f = ImageFont.truetype(TTF, px * SS); s.px = px; s.shear = shear
    def width(s, t):
        w = s.f.getlength(t) / SS
        return w + sum(2 for i, c in enumerate(t) if c in PUNCT and i + 1 < len(t))   # 부호 뒤 여백
def draw_text(canvas, xy, lines, font, lh, color=(255, 255, 255)):
    """canvas = RGB float 배열. 4배 표본으로 글자 가림막 → 그림자(오른쪽 아래 2px, 흐림) → 흰 글자"""
    H, Wd = canvas.shape[:2]; m = Image.new('L', (Wd * SS, H * SS), 0); d = ImageDraw.Draw(m)
    x0, y0 = xy
    for i, ln in enumerate(lines):
        x = x0 * SS; y = (y0 + i * lh) * SS
        for j, c in enumerate(ln):
            d.text((x, y), c, font=font.f, fill=255)
            x += font.f.getlength(c) + (2 * SS if c in PUNCT and j + 1 < len(ln) else 0)
    if font.shear:
        m = m.transform(m.size, Image.AFFINE, (1, font.shear, -font.shear * (y0 + lh) * SS, 0, 1, 0), Image.BICUBIC)
    a = np.array(m.resize((Wd, H), Image.LANCZOS)).astype(np.float32) / 255
    sh = cv2.GaussianBlur(np.roll(np.roll(a, 2, 0), 2, 1), (0, 0), 1.0); sh = np.clip(sh * 1.6, 0, 1) * 0.85
    canvas *= (1 - sh[:, :, None])
    canvas[:] = canvas * (1 - a[:, :, None]) + np.array(color, np.float32) * a[:, :, None]
def wrap(text, font, width):
    words = re.split(r'(?<=[ ])|(?<=[,.!?:;…])(?=\S)', text); out = []; cur = ''
    for w in words:
        if not w: continue
        t = cur + w
        if font.width(t.rstrip()) > width and cur.strip():
            out.append(cur.rstrip()); cur = w.lstrip()
        else: cur = t
    if cur.strip(): out.append(cur.rstrip())
    return out
def stars(im):
    y = ((im[:, :, 0] > 170) & (im[:, :, 1] > 140) & (im[:, :, 2] < 110)); y[:, :385] = False; y[:, 425:] = False
    n_, lab, st, cen = cv2.connectedComponentsWithStats(y.astype(np.uint8))
    return sorted(int(cen[i][1]) for i in range(1, n_) if st[i, 4] > 40)
def photo_top(im):
    lum = im.mean(2); sat = im.max(2) - im.min(2)
    th = cv2.morphologyEx(((lum > 170) & (sat < 60)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n_, lab, st, _ = cv2.connectedComponentsWithStats(th)
    t = [st[i, 1] for i in range(1, n_) if st[i, 4] > 150 and st[i, 0] > 380 and st[i, 1] > 120]
    return min(t) if t else 470
TITLE = Font(23, 0.2); LABEL = Font(17, 0.2); BODY = Font(14); BODY13 = Font(13); BODY12 = Font(12)
def render(n):
    en = np.array(Image.open(W('en', n + '.png')).convert('RGB')).astype(np.float32)
    cv = np.array(Image.open(W('plate', n + '.png')).convert('RGB')).astype(np.float32)
    m = dict(MATCH[n]); m.update(FIX.get(n, {})); warn = []
    title = squeeze(KO[m['title']]); desc = SPECIAL_DESC.get(n) or squeeze(KO[m['desc']])
    draw_text(cv, (53, 37), [title], TITLE, 26)
    if TITLE.width(title) + 53 > 380: warn.append('제목 넘침 %d' % (TITLE.width(title) + 53))
    dl = wrap(squeeze(desc), BODY, 312)
    if len(dl) > 5: warn.append('설명 %d줄' % len(dl))
    draw_text(cv, (64, 336), dl, BODY, 18)
    hs = HINTS.get(n)
    if hs:
        draw_text(cv, (422, 64), [squeeze(HK['H000'])], LABEL, 22)
        st = stars(en); pt = photo_top(en)
        if len(st) != len(hs): warn.append('별 %d·힌트 %d' % (len(st), len(hs)))
        for k, h in enumerate(hs):
            top = st[k] - 8 if k < len(st) else (st[-1] + 60)
            lim = (st[k + 1] - 10) if k + 1 < len(st) else pt - 4
            for f, lh in ((BODY, 18), (BODY13, 16), (BODY12, 15)):      # 넘치면 글자 한 단계씩 줄임
                hl = wrap(squeeze(h), f, 172)
                if top + lh * len(hl) <= lim + 4: break
            else: warn.append('힌트%d 넘침(%d줄, 칸 %d줄)' % (k + 1, len(hl), (lim - top + 4) // lh))
            draw_text(cv, (421, top), hl, f, lh)
    os.makedirs(W('ko'), exist_ok=True)
    Image.fromarray(cv.clip(0, 255).round().astype(np.uint8)).save(W('ko', n + '.png'))
    return warn
if __name__ == '__main__':
    names = sys.argv[1:] or sorted(os.path.basename(f)[:-4] for f in glob.glob(W('plate', '*.png')))
    bad = {}
    for n in names:
        w = render(n)
        if w: bad[n] = w
    for k, v in bad.items(): print(k, v)
    print('그림', len(names), '경고', len(bad))
