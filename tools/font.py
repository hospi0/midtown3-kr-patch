# -*- coding: utf-8 -*-
r"""글꼴(.dif + .cdds) 만들기(2026-12-17)
라틴 글자 = 원본 장 화소·글자표 그대로 옮김, 한글 = TTF 4배 표본 렌더(파란 채널 = 세기, DXT1)
dif 글자 줄: 코드 A B C 기준선위높이 x0 y0 x1 y1(끝 제외) · 전진 = A+B+C · 뒤에 kerning 구역"""
import os, sys, struct, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdds
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FD = 'C:/claude/utils/font/'
FONTS = {'나눔고딕엑스트라볼드': FD + 'nanum-gothic/NanumGothicExtraBold.ttf',
         '맑은고딕볼드': 'C:/Windows/Fonts/malgunbd.ttf',
         '검은고딕(블랙한산스)': FD + 'blackhansans/BlackHanSans-Regular.ttf'}
ITALIC = {'fgheavy16i': 0.2, 'abitalic22': 0.2}
def zips():
    return (zipfile.ZipFile(os.path.join(ROOT, 'work/usa/Data_hd.zip')),
            zipfile.ZipFile(os.path.join(ROOT, 'work/usa/Data_dvd.zip')))
def load(name):
    h, v = zips()
    L = h.read('Menu/Font/%s.dif' % name).decode('latin1').replace('\r', '').split('\n')
    n = int(L[7]); hdr = L[:7]
    G = []
    for x in L[8:8 + n]:
        r = x.split('\t'); G.append([int(r[0])] + [int(float(v)) for v in r[1:4]] + [int(v) for v in r[4:9]])
    kern = L[8 + n:]
    raw, _ = cdds.unpack(v.read('Menu/Font/%s.cdds' % name))
    im = np.array(Image.open(__import__('io').BytesIO(raw)).convert('RGBA'))[:, :, 2]
    return hdr, G, kern, im
def render(ch, ttf, px, shear=0.0, SS=4):
    """한 글자 → (세기 배열 uint8, A, C, 기준선 위 높이)"""
    F = ImageFont.truetype(ttf, px * SS)
    asc, desc = F.getmetrics(); W = px * SS * 3; H = (asc + desc) + px * SS
    im = Image.new('L', (W, H), 0); d = ImageDraw.Draw(im)
    ox = px * SS; d.text((ox, 0), ch, font=F, fill=255)
    if shear:
        im = im.transform(im.size, Image.AFFINE, (1, shear, -shear * asc, 0, 1, 0), Image.BICUBIC)
    adv = F.getlength(ch) / SS
    a = np.array(im); ys, xs = np.nonzero(a > 8)
    if not len(xs): return np.zeros((0, 0), np.uint8), 0, round(adv), 0
    x0 = (xs.min() // SS) * SS; x1 = -(-(xs.max() + 1) // SS) * SS
    y0 = (ys.min() // SS) * SS; y1 = -(-(ys.max() + 1) // SS) * SS
    c = a[y0:y1, x0:x1].astype(np.float32)
    g = c.reshape((y1 - y0) // SS, SS, (x1 - x0) // SS, SS).mean((1, 3))
    A = (x0 - ox) // SS; B = g.shape[1]; top = (asc - y0) // SS
    return g.round().astype(np.uint8), A, round(adv) - A - B, top
def hangul_px(ttf, target, shear=0.0):
    """'한' 잉크 높이가 target 이 되는 글자 크기"""
    best = None
    for px in range(6, 40):
        g, A, C, top = render('한', ttf, px, shear)
        if best is None or abs(g.shape[0] - target) < abs(best[1] - target): best = (px, g.shape[0])
    return best[0]

def draw_line(canvas, x, y, text, G, im, ttf, px, shear=0.0, color=(255, 255, 255)):
    """원본 글자표 + 한글 렌더로 한 줄 찍기(기준선 y). canvas = RGB numpy float"""
    gm = {g[0]: g for g in G}
    for ch in text:
        o = ord(ch)
        if o in gm and not (0xAC00 <= o <= 0xD7A3):
            c, A, B, C, top, x0, y0, x1, y1 = gm[o]; bm = im[y0:y1, x0:x1]
        else:
            bm, A, C, top = render(ch, ttf, px, shear); B = bm.shape[1] if bm.size else 0
        if bm.size:
            X = int(x + A); Y = int(y - top); h, w = bm.shape
            a = bm[:, :, None] / 255.0
            canvas[Y:Y + h, X:X + w] = canvas[Y:Y + h, X:X + w] * (1 - a) + np.array(color) * a
        x += A + B + C
    return x

# ---------------- 실제 장 만들기 ----------------
TTF = FONTS['맑은고딕볼드']          # 12-17 하스피 «2»
PUNCT_PAD = ',.!?:;'
HANGUL_EXTRA = 2     # 한글 잉크 높이 = 대문자 높이 + 2 (fgheavy16 → 16px, 12-17 하스피 «2번»)
FONTSET = ['fgheavy12', 'fgheavy16', 'fgheavy16i', 'abitalic22', 'impact12', 'impact14']
def kglyph(ch, px, sh):
    bm, A, C, top = render(ch, TTF, px, sh)
    if not bm.size: return bm, 0, 0, round(px * 0.3), 0
    return bm, 1, bm.shape[1], 0, top            # 한글 전진 = 1 + 잉크 폭 (좁힘, 12-17)
def dxt1_blue(a, keep=None):
    """세기(H×W uint8) → DXT1(파란 채널, 0·85·170·255 네 단계). keep=(원본 DXT1 바이트, 원본 폭, 원본 높이) 영역은 원본 블록 그대로"""
    H, W = a.shape; out = bytearray()
    q = np.clip(np.rint(a.astype(np.float32) / 85.0), 0, 3).astype(np.int32)   # 0..3
    idxmap = np.array([1, 3, 2, 0])      # 값 0→c1(검정)=1, 85→3, 170→2, 255→c0=0
    for by in range(0, H, 4):
        for bx in range(0, W, 4):
            if keep and by < keep[2] and bx < keep[1]:
                k0 = ((by // 4) * (keep[1] // 4) + bx // 4) * 8; out += keep[0][k0:k0 + 8]; continue
            blk = q[by:by + 4, bx:bx + 4]
            if not blk.any():
                out += b'\0' * 8; continue
            bits = 0
            for k, v in enumerate(idxmap[blk].ravel()): bits |= int(v) << (2 * k)
            out += struct.pack('<HHI', 0x001F, 0x0000, bits)
    return bytes(out)
def build(name, chars):
    """원본 장 위 왼쪽에 그대로 두고 한글을 빈 자리에 선반 쌓기 → (dif 바이트, cdds 바이트, 미리보기 배열)"""
    hdr, G, kern, im = load(name); sh = ITALIC.get(name, 0)
    cap = [g for g in G if g[0] == ord('H')][0][4]; px = hangul_px(TTF, cap + HANGUL_EXTRA, sh)
    have = {g[0] for g in G}
    new = sorted({c for c in chars if ord(c) not in have})
    bad = [c for c in new if not (0xAC00 <= ord(c) <= 0xD7A3 or c in '…·「」『』～–〈〉')]
    assert not bad, ('글꼴에 넣을 수 없는 글자', name, bad)
    R = [(c,) + kglyph(c, px, sh) for c in new]
    oh, ow = im.shape; W = max(1024, ow)
    for H in (256, 512, 1024, 2048):
        if H < oh: continue
        pos = []; x = ow; y = 0; rowh = 0; ok = True
        for c, bm, A, B, C, top in R:
            h, w = bm.shape if bm.size else (0, 0)
            if x + w + 1 > W:                       # 줄 바꿈: 원본 장 오른쪽(y<oh)은 x=ow 부터, 그 아래는 x=0 부터
                y += rowh + 1; rowh = 0
                x = ow if y + h <= oh else 0
                if x == 0 and y < oh: y = oh
            if y + h > H: ok = False; break
            pos.append((x, y)); x += w + 1; rowh = max(rowh, h)
        if ok: break
    else: raise ValueError('장이 모자람 ' + name)
    a = np.zeros((H, W), np.uint8); a[:oh, :ow] = im
    lines = []
    sp = [g for g in G if g[0] == 32][0]; pad = round((sp[1] + sp[2] + sp[3]) * 0.6)
    for g in G:
        g = list(g)
        if chr(g[0]) in PUNCT_PAD: g[3] += pad      # 부호 뒤 공백을 지우는 대신 부호 오른쪽 여백(12-17 전역 규칙)
        lines.append('\t'.join(map(str, g)))
    for (c, bm, A, B, C, top), (x, y) in zip(R, pos):
        h, w = bm.shape if bm.size else (0, 0)
        if w: a[y:y + h, x:x + w] = bm
        lines.append('\t'.join(map(str, [ord(c), A, B, C, top, x, y, x + w, y + h])))
    rects = sorted((int(t[5]), int(t[6]), int(t[7]), int(t[8])) for t in (l.split('\t') for l in lines) if int(t[7]) > int(t[5]))
    for i in range(len(rects)):                     # ★글자 사각형 겹침 = 빌드 실패(12-17 fgheavy16i 제→지 등 90쌍)
        for j in range(i + 1, len(rects)):
            ra, rb = rects[i], rects[j]
            if rb[0] >= ra[2]: break
            assert not (ra[1] < rb[3] and rb[1] < ra[3]), ('글자 칸 겹침', name, ra, rb)
    # ★게임은 글자표를 코드 순 이분 탐색 — 정렬 안 하면 이웃 글자로 바뀜(12-17 컨→탈, 제→지, 켬 깨짐)
    lines.sort(key=lambda l: int(l.split('\t')[0]))
    cs = [int(l.split('\t')[0]) for l in lines]; assert all(a < b for a, b in zip(cs, cs[1:])), '글자표 코드 정렬·중복'
    hd = hdr[:3] + [str(W), str(H)] + hdr[5:7] + [str(len(lines))]
    dif = ('\r\n'.join(hd + lines + kern)).encode('latin1')
    raw0 = cdds.unpack(zips()[1].read('Menu/Font/%s.cdds' % name))[0]
    assert raw0[84:88] == b'DXT1' and struct.unpack_from('<I', raw0, 28)[0] <= 1
    h0 = bytearray(raw0[:0x80])
    struct.pack_into('<III', h0, 12, H, W, W * H // 2)
    dds = bytes(h0) + dxt1_blue_fit(a, (raw0[0x80:], ow, oh))
    return dif, cdds.pack(dds), a

def dxt1_blue_fit(a, keep=None):
    """블록마다 파란 끝값(5비트) 쌍을 골라 오차 최소(12-17 «저해상도» 지적 — 고정 4단계 대신)"""
    H, W = a.shape; out = bytearray()
    lv = np.round(np.arange(32) * 255 / 31).astype(np.int32)        # 5비트 → 8비트
    for by in range(0, H, 4):
        for bx in range(0, W, 4):
            if keep and by < keep[2] and bx < keep[1]:
                k0 = ((by // 4) * (keep[1] // 4) + bx // 4) * 8; out += keep[0][k0:k0 + 8]; continue
            blk = a[by:by + 4, bx:bx + 4].astype(np.int32).ravel()
            if not blk.any(): out += b'\0' * 8; continue
            lo = int(blk.min() * 31 / 255); hi = int(round(blk.max() * 31 / 255))
            best = None
            for h in range(max(hi - 1, 1), min(hi + 2, 32)):
                for l in range(max(lo - 1, 0), min(lo + 2, h)):
                    c0, c1 = lv[h], lv[l]
                    pal = np.array([c0, c1, (2 * c0 + c1) // 3, (c0 + 2 * c1) // 3])
                    d = np.abs(blk[:, None] - pal[None, :]); idx = d.argmin(1); e = int(d.min(1).sum())
                    if best is None or e < best[0]: best = (e, h, l, idx)
            e, h, l, idx = best
            bits = 0
            for k, v in enumerate(idx): bits |= int(v) << (2 * k)
            out += struct.pack('<HHI', h, l, bits)          # c0 > c1 → 4색 모드
    return bytes(out)

# ---------------- 2배 텍스처(12-17 하스피 «저해상도» → 시험) ----------------
# 게임은 dif 좌표를 «머리의 W·H»로 나눠 UV 로 씀(0x237DAF) → 머리·좌표는 1배 그대로, 실제 DDS 만 S배
def kglyph2(ch, px, sh, S):
    """S배 렌더 → (S배 비트맵(높이·폭 S의 배수, 위쪽 채움으로 기준선 맞춤), A, B, C, top) — A·B·C·top 은 1배 단위"""
    bm, A2, C2, top2 = render(ch, TTF, px * S, sh)
    if not bm.size: return bm, 0, 0, round(px * 0.3), 0
    padt = (-top2) % S; top2 += padt
    h, w = bm.shape; H2 = -(-(h + padt) // S) * S; W2 = -(-w // S) * S
    b = np.zeros((H2, W2), np.uint8); b[padt:padt + h, :w] = bm
    return b, 1, W2 // S, 0, top2 // S
def build2(name, chars, S=2):
    hdr, G, kern, im = load(name); sh = ITALIC.get(name, 0)
    cap = [g for g in G if g[0] == ord('H')][0][4]; px = hangul_px(TTF, cap + 1, sh)
    have = {g[0] for g in G}
    new = sorted({c for c in chars if ord(c) not in have})
    bad = [c for c in new if not (0xAC00 <= ord(c) <= 0xD7A3 or c in '…·「」『』～–〈〉')]
    assert not bad, ('글꼴에 넣을 수 없는 글자', name, bad)
    R = [(c,) + kglyph2(c, px, sh, S) for c in new]
    oh, ow = im.shape; W = max(1024, ow)          # 1배 단위 장 크기(머리에 적음)
    for H in (256, 512, 1024, 2048):
        if H < oh: continue
        pos = []; x = ow; y = 0; rowh = 0; ok = True
        for c, bm, A, B, C, top in R:
            h, w = (bm.shape[0] // S, bm.shape[1] // S) if bm.size else (0, 0)
            if x + w + 1 > W:                       # 줄 바꿈: 원본 장 오른쪽(y<oh)은 x=ow 부터, 그 아래는 x=0 부터
                y += rowh + 1; rowh = 0
                x = ow if y + h <= oh else 0
                if x == 0 and y < oh: y = oh
            if y + h > H: ok = False; break
            pos.append((x, y)); x += w + 1; rowh = max(rowh, h)
        if ok: break
    else: raise ValueError('장이 모자람 ' + name)
    a = np.zeros((H * S, W * S), np.uint8)
    up = Image.fromarray(im).resize((ow * S, oh * S), Image.LANCZOS)     # 라틴 = 원본을 S배로 매끄럽게
    a[:oh * S, :ow * S] = np.array(up)
    lines = []
    sp = [g for g in G if g[0] == 32][0]; pad = round((sp[1] + sp[2] + sp[3]) * 0.6)
    for g in G:
        g = list(g)
        if chr(g[0]) in PUNCT_PAD: g[3] += pad
        lines.append('\t'.join(map(str, g)))
    for (c, bm, A, B, C, top), (x, y) in zip(R, pos):
        if bm.size: a[y * S:y * S + bm.shape[0], x * S:x * S + bm.shape[1]] = bm
        h, w = (bm.shape[0] // S, bm.shape[1] // S) if bm.size else (0, 0)
        lines.append('\t'.join(map(str, [ord(c), A, B, C, top, x, y, x + w, y + h])))
    hd = hdr[:3] + [str(W), str(H)] + hdr[5:7] + [str(len(lines))]
    dif = ('\r\n'.join(hd + lines + kern)).encode('latin1')
    raw0 = cdds.unpack(zips()[1].read('Menu/Font/%s.cdds' % name))[0]
    h0 = bytearray(raw0[:0x80]); RW, RH = W * S, H * S
    struct.pack_into('<III', h0, 12, RH, RW, RW * RH // 2)
    dds = bytes(h0) + dxt1_blue_fit(a)
    return dif, cdds.pack(dds), a
