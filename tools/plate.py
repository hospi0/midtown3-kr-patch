# -*- coding: utf-8 -*-
r"""로딩 그림 빈 판(12-17 2판)
지울 곳(영어판) = 글자 구역(제목 띠·힌트 칸·설명 상자) 안의 «흰 글자»를 팽창(그림자 포함) − 별(노랑)·사진틀(굵은 흰 덩어리)·지도 상자
메울 값 = 같은 배경 묶음(이름에서 LoadingNN 뗀 것)의 영·불·일 모든 판에서 «글자·별·흰 덩어리가 아닌» 후보 중 가장 많이 일치(±12)하는 값들의 평균
        일치 2개 미만이면 cv2.inpaint
python tools/plate.py [이름…] → work/load/plate/ · work/load/mask/(초록 = 후보로 메움, 빨강 = 덧칠)"""
import os, sys, glob, re, numpy as np, cv2
from PIL import Image
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = lambda *p: os.path.join(ROOT, 'work', 'load', *p)
LANGS = ('en', 'fr', 'jp')
ZONES = [(18, 24, 640, 66), (388, 58, 640, 440), (57, 334, 380, 440)]   # 제목 띠 · 힌트 칸(오른쪽 전체) · 설명 상자 안
MAP = (50, 67, 388, 322)
BOX = (48, 326, 388, 434)          # 설명 상자 테두리
K3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
def ci(d, n):
    m = {f.lower(): f for f in os.listdir(W(d))}; return np.array(Image.open(W(d, m[n.lower()]))).astype(np.int16)
def group(n): return re.sub(r'_Loading\d\d$', '', n[:-4])
def occ(im):
    """글자(흰·밝은 저채도)·별(노랑)·흰 덩어리 → (글자 가림막, 쓰지 말 곳)"""
    lum = im.mean(2); sat = im.max(2) - im.min(2)
    white = ((lum > 140) & (sat < 70)).astype(np.uint8)
    blob = cv2.morphologyEx(white, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8))          # 사진틀 같은 굵은 흰 덩어리
    # 사진 더미 = 큰 흰 덩어리들을 감싼 볼록 다각형 전체(사진 속까지) 보호
    n_, lab, st, _ = cv2.connectedComponentsWithStats(blob)
    hull = np.zeros_like(blob)
    pts = [np.column_stack(np.nonzero(lab == i)[::-1]) for i in range(1, n_) if st[i, 4] > 250 and st[i, 0] > 380]
    if pts:
        h = cv2.convexHull(np.concatenate(pts).astype(np.int32)); cv2.fillConvexPoly(hull, h, 1)
    blob = cv2.dilate(blob | hull, np.ones((9, 9), np.uint8))
    white = ((lum > 190) & (sat < 45)).astype(np.uint8)                               # 글자 = 거의 순백
    star = ((im[:, :, 0] > 150) & (im[:, :, 1] > 120) & (im[:, :, 2] < 110)).astype(np.uint8)
    star = cv2.dilate(star, np.ones((5, 5), np.uint8))
    text = (white & ~blob.astype(bool)).astype(np.uint8)
    t1 = cv2.dilate(text, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7)))
    t2 = cv2.dilate(text, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
    t2 = np.roll(np.roll(t2, 4, 0), 4, 1)                     # 그림자: 오른쪽 아래로 번짐
    text = (t1 | t2).astype(bool)
    bad = text | blob.astype(bool) | star.astype(bool)
    return text, bad, blob.astype(bool), star.astype(bool)
def zone_mask(shape):
    z = np.zeros(shape, bool)
    for x0, y0, x1, y1 in ZONES: z[y0:y1, x0:x1] = True
    x0, y0, x1, y1 = MAP; z[y0:y1, x0:x1] = False
    return z
_c = {}
def cand(n):
    if n not in _c:
        L = []
        for a in (ci(l, n) for l in LANGS):
            bad = occ(a)[1]
            if '_Career_' in n: bad = bad | cv2.dilate(sil(a).astype(np.uint8), np.ones((25, 25), np.uint8)).astype(bool)       # ★다른 그림 사진 조각이 배경 후보로 섞이던 것(12-17)
            L.append((a, bad))
        _c[n] = L
    return _c[n]
RECTS = {}
for _l in open(W('ocr_rects.txt'), encoding='utf-8', errors='replace').read().splitlines():
    a, _, b = _l.partition('\t'); RECTS[a.lower()] = [tuple(map(int, r.split(','))) for r in b.split(';') if r]
def rectmask(n, shape):
    m = np.zeros(shape, bool)
    for x, y, w, h in RECTS.get(n.lower(), []):
        m[max(y - 3, 0):y + h + 6, max(x - 3, 0):x + w + 7] = True      # 오른쪽 아래 = 그림자
    return m
def coons(out, tr):
    """tr 덩어리 = 위·왼·오른 경계(바깥 3줄 평균)를 거리 역수 제곱으로 섞어 채우고 살짝 흐림"""
    f = out.astype(np.float32); ys, xs = np.nonzero(tr)
    ya, xa, xb = ys.min(), xs.min(), xs.max()
    top = f[max(ya - 3, 0):max(ya, 1)].mean(0)
    lef = f[:, max(xa - 3, 0):max(xa, 1)].mean(1); rig = f[:, min(xb + 1, 639):min(xb + 4, 640)].mean(1)
    for y, x in zip(ys, xs):
        w = np.array([1 / (y - ya + 1), 1 / (x - xa + 1), 1 / (xb - x + 1)]) ** 2
        f[y, x] = (w[0] * top[x] + w[1] * lef[y] + w[2] * rig[y]) / w.sum()
    bl = cv2.GaussianBlur(f, (0, 0), 2); f[tr] = bl[tr]
    return f.round().clip(0, 255).astype(np.uint8)
def box_bottom(im):
    """설명 상자 아래 테두리(밝은 가로줄) 첫 행 — 그림마다 다름(425~435)"""
    r = (im[:, 80:360].mean(2) > 120).mean(1)
    y = [y for y in range(418, 442) if r[y] > 0.9]
    assert y, '설명 상자 아래 테두리를 못 찾음'
    return y[0]
def plate(n, names):
    im = ci('en', n); YB = box_bottom(im) - 2; text, bad, blob, star = occ(im)
    M = rectmask(n, text.shape) & zone_mask(text.shape) & ~star
    MP = n.startswith('MultiPlayer_') and '_Checkpoint_' not in n
    if '_Career_' not in n:                    # 사진 더미 없는 그림: OCR 이 놓친 흰 글자도(덩어리 보호 없이)
        lum = im.mean(2); sat = im.max(2) - im.min(2)
        w = ((lum > 190) & (sat < 45)).astype(np.uint8)
        w = cv2.dilate(w, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) | np.roll(np.roll(cv2.dilate(w, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))), 4, 0), 4, 1)
        M |= w.astype(bool) & zone_mask(text.shape) & ~star
    else:                                      # 커리어: 온전한 사진 윤곽(영불일 합침) 위의 흰 글자도, 윤곽 안은 OCR 글자만
        lum = im.mean(2); sat = im.max(2) - im.min(2)
        S, PX, off, _ = stack(n); SD = cv2.dilate(S.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
        ptop = np.nonzero(S.any(1))[0].min() if S.any() else 440
        rm = np.zeros(M.shape, bool)                   # OCR 글자 사각형(사진·바퀴·번호판을 읽은 헛것은 빼고)
        for x, y, w_, h_ in RECTS.get(n.lower(), []):
            if y > 100 and x > 375 and (x + w_ < 418 or y > ptop + 14): continue
            if x > 375 and y + h_ > ptop + 25: continue
            rm[max(y - 3, 0):y + h_ + 6, max(x - 3, 0):x + w_ + 7] = True
        w = ((lum > 190) & (sat < 45)).astype(np.uint8); w[ptop + 14:, 380:] = 0; w[SD & (np.arange(480)[:, None] > ptop + 3)] = 0
        w[100:, 380:418] = 0                           # 별 왼쪽 배경 하이라이트
        own = stack(n)[3][0] if S.any() else S; w[S & own] = 0
        w = cv2.dilate(w, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) | np.roll(np.roll(cv2.dilate(w, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11))), 4, 0), 4, 1)
        M = (rm | w.astype(bool)) & zone_mask(text.shape) & ~star
        M[100:, 380:412] = False                       # 별 왼쪽·설명 상자 옆은 글자 없음(원본 그대로)
        PM = M & SD; M &= ~SD                          # 사진 위는 배경 메우기에서 빼고 마지막에 사진 화소로
    # ★설명 상자 테두리 띠는 절대 안 지움(밝은 하이라이트를 글자로 오판해 구멍, 12-17 하스피)
    ring = np.zeros(M.shape, bool); bx0, by0, bx1, by1 = BOX; ring[by0:by1 + 6, bx0:bx1] = True; ring[334:YB, 57:380] = False      # 테두리 바로 위 두 줄은 글자가 안 닿음 — 원본 그대로
    M &= ~ring
    # 제목 띠는 글자가 걸친 가로 범위 × (띠 위 ~ 지도 테두리 바로 위) 통째로(배경이 흐린 사진인 묶음만)
    x0, y0, x1, y1 = ZONES[0]; tm = M[y0:y1, x0:x1]
    if tm.any() and not MP:
        cs = np.nonzero(tm.any(0))[0]; ys0 = np.nonzero(tm.any(1))[0][0] + y0
        M[ys0:MAP[1] - 3, x0 + cs[0]:x0 + cs[-1] + 1] = True
    ys, xs = np.nonzero(M)
    C = []; V = []
    for k in names:
        if group(k) != group(n): continue
        for a, b in cand(k): C.append(a[ys, xs]); V.append(~b[ys, xs])
    C = np.stack(C).astype(np.int16); V = np.stack(V)          # K×P×3, K×P
    K, P = V.shape; best = np.zeros((P, 3)); sup = np.zeros(P, int)
    for i in range(K):
        close = (np.abs(C - C[i][None]).max(2) <= 12) & V & V[i][None]
        s = close.sum(0); s[~V[i]] = 0
        upd = s > sup
        if upd.any():
            w = close[:, upd]; best[upd] = (C[:, upd] * w[:, :, None]).sum(0) / w.sum(0)[:, None]; sup[upd] = s[upd]
    single = sum(1 for k in names if group(k) == group(n)) == 1
    out = im.astype(np.uint8).copy(); ok = sup >= (1 if single else 2)
    out[ys[ok], xs[ok]] = best[ok].round().astype(np.uint8)
    rest = np.zeros(M.shape, np.uint8); rest[ys[~ok], xs[~ok]] = 1
    # 제목 띠: 채울 수 없는 화소는 세로줄 위쪽 배경(가림막 바로 위 3줄 평균)으로 → 가림막 안만 흐리게(지도 테두리 안 끌어옴)
    x0, y0, x1, y1 = ZONES[0]; R = rest.astype(bool)
    # «Hot hints:» 자리(모든 판 같은 자리라 후보 없음)도 사각형 통째로 경계 섞기
    lx0, ly0, lx1, ly1 = 405, 58, 640, 94
    lm = M[ly0:ly1, lx0:lx1]
    if lm.any() and '_Career_' not in n or (lm.any() and '_Career_' in n):
        ys_, xs_ = np.nonzero(lm); M[ly0 + ys_.min():ly0 + ys_.max() + 1, lx0 + xs_.min():lx0 + xs_.max() + 1] = True
    tz = np.zeros(M.shape, bool); tz[y0:y1 + 6, x0:x1] = True; tz[ly0:ly1, lx0:lx1] = True
    tr = (M & tz) if not MP else np.zeros(M.shape, bool)          # 제목 띠는 후보값 말고 전부 위쪽 배경으로(띠 무늬 고르게)
    for part in ([tr & (np.arange(M.shape[0])[:, None] < 58) | (tr & (np.arange(M.shape[1])[None, :] < 400))], [tr & ~((np.arange(M.shape[0])[:, None] < 58) | (np.arange(M.shape[1])[None, :] < 400))])[0:2]:
        part = part[0] if isinstance(part, list) else part
        if not part.any(): continue
        out = coons(out, part)
    if False:
        f = out.astype(np.float32); ys, xs = np.nonzero(tr)
        ya, yb = ys.min(), ys.max(); xa, xb = xs.min(), xs.max()
        top = f[max(ya - 3, 0):ya].mean(0)                        # 가로 방향 위 경계
        lef = f[:, max(xa - 3, 0):xa].mean(1); rig = f[:, xb + 1:xb + 4].mean(1)
        for y, x in zip(ys, xs):
            dt = y - ya + 1; dl = x - xa + 1; dr = xb - x + 1
            w = np.array([1 / dt, 1 / dl, 1 / dr]) ** 2
            f[y, x] = (w[0] * top[x] + w[1] * lef[y] + w[2] * rig[y]) / w.sum()
        bl = cv2.GaussianBlur(f, (0, 0), 2)
        f[tr] = bl[tr]; out = f.round().clip(0, 255).astype(np.uint8)
    rr = (R & ~tr).astype(np.uint8)
    keep = np.zeros(M.shape, bool)
    for a0, b0, a1, b1 in (MAP, BOX):
        keep[max(b0 - 4, 0):b1 + 4, max(a0 - 4, 0):a1 + 4] = True
    if '_Career_' in n: keep |= cv2.dilate(SD.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)   # 덧칠이 사진 색 끌어오지 않게
    keep &= ~M
    out = cv2.inpaint(out[:, :, ::-1].copy(), (rr.astype(bool) | keep).astype(np.uint8), 3, cv2.INPAINT_TELEA)[:, :, ::-1].copy()
    out[keep] = im.astype(np.uint8)[keep]
    # 메운 자리 살짝 흐리게(배경이 흐린 사진이라 얼룩만 줄임) — 제목 띠는 이미 처리
    fm = M & ~tr
    if fm.any():
        src_ = out.copy()
        fr = np.zeros(M.shape, bool); fr[BOX[1]:BOX[3] + 4, BOX[0] - 4:BOX[2] + 4] = True; fr[334:YB, 60:377] = False; fr &= ~M   # 설명 상자 테두리 색도 번지지 않게
        fr |= np.zeros_like(fr); bx = np.zeros(M.shape, bool); bx[334:YB, 60:377] = True
        src_[fr] = near_fill(out, bx)[fr]
        if '_Career_' in n and SD.any():               # 사진틀 흰색이 흐림에 번지지 않게: 사진 자리를 둘레 배경으로 임시로 채움
            SK = cv2.dilate(SD.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
            src_[SK] = near_fill(out, ~SK & ~star)[SK]
        md = cv2.medianBlur(src_, 5)                    # 다른 판 그림자 점(검은 점) 제거(12-17 «꿀팁 둘째 줄 찌꺼기»)
        md = cv2.medianBlur(md, 5)
        out = out.copy(); out[fm] = md[fm]
        src_[fm] = md[fm]; f = out.astype(np.float32); bl = cv2.GaussianBlur(src_.astype(np.float32), (0, 0), 1.6)
        f[fm] = bl[fm]; out = f.round().clip(0, 255).astype(np.uint8)
    if '_Career_' in n:
        out = out.copy(); out[SD] = im.astype(np.uint8)[SD]; out[PM & S] = PX[PM & S]
        out = ring_fix(n, im, out, M | PM, S)
    # 힌트 칸: 글자가 있던 범위(가림막 테두리 +4) 안에서 흐린 배경보다 25 넘게 어두운 점 = 남은 그림자 → 배경값(별·사진 제외)
    hz = np.zeros(M.shape, bool); hz[58:440, 415:640] = True
    hm = M & hz
    if hm.any():
        rng = cv2.dilate(hm.astype(np.uint8), np.ones((9, 9), np.uint8)).astype(bool) & hz & ~star & ~blob
        if '_Career_' in n: rng &= ~cv2.dilate(SD.astype(np.uint8), np.ones((25, 25), np.uint8)).astype(bool)   # 사진틀 흰색이 평균에 섞여 번짐
        f = out.astype(np.float32); est = cv2.GaussianBlur(cv2.medianBlur(out, 7).astype(np.float32), (0, 0), 3)
        dark = rng & ((est.mean(2) - f.mean(2)) > 25)
        dark = cv2.dilate(dark.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool) & rng
        f[dark] = est[dark]; out = f.round().clip(0, 255).astype(np.uint8)
    # 별 오른쪽에 남은 영어 첫 글자 획(별 보호 띠에 걸린 흰 화소)
    yel = ((im[:, :, 0] > 150) & (im[:, :, 1] > 120) & (im[:, :, 2] < 110)).astype(np.uint8); yel[:, :385] = 0; yel[:, 425:] = 0
    n_, lab, st, _ = cv2.connectedComponentsWithStats(yel); hz2 = np.zeros(M.shape, np.uint8)
    for i in range(1, n_):
        if st[i, 4] > 40:
            c = cv2.convexHull(np.column_stack(np.nonzero(lab == i)[::-1]).astype(np.int32)); one = np.zeros_like(hz2); cv2.fillConvexPoly(one, c, 1)
            xr = st[i, 0] + st[i, 2]; box = np.zeros_like(hz2); box[max(st[i, 1] - 4, 0):st[i, 1] + st[i, 3] + 6, xr - 2:xr + 8] = 1
            hz2 |= box & ~cv2.dilate(one, np.ones((3, 3), np.uint8))
    lum = out.astype(int).mean(2); tick = hz2.astype(bool) & (lum > cv2.medianBlur(out, 9).astype(int).mean(2) + 30)
    if tick.any():
        t = cv2.dilate(tick.astype(np.uint8), np.ones((3, 3), np.uint8)) & hz2
        out = cv2.inpaint(out[:, :, ::-1].copy(), t, 3, cv2.INPAINT_TELEA)[:, :, ::-1].copy()
    return out, M, rest.astype(bool)
def near_fill(a, ok):
    """ok 아닌 화소를 가장 가까운 ok 화소 값으로"""
    _, lb = cv2.distanceTransformWithLabels((~ok).astype(np.uint8), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
    ys, xs = np.nonzero(ok); lut = np.zeros((lb.max() + 1, 3), np.uint8); lut[lb[ys, xs]] = a[ys, xs]
    return lut[lb]
def ring_fix(n, im, out, G, S):
    """사진 둘레(14px) 지운 자리 = 사진 위치가 같은 다른 언어판(일본판은 전부 같은 자리)의 글자 없는 실제 화소 — 테두리 계단·그림자까지 원본 그대로"""
    ring = cv2.dilate(S.astype(np.uint8), np.ones((29, 29), np.uint8)).astype(bool) & ~S & G
    for l, d, dx, dy in stack(n)[2]:
        if dx or dy or d > 1: continue
        a = ci(l, n); lum = a.mean(2); sat = a.max(2) - a.min(2); near = cv2.dilate(S.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
        t = ((lum > 170) & (sat < 60) & ~near).astype(np.uint8)            # 그 판의 글자
        t = cv2.dilate(t, np.ones((7, 7), np.uint8)) | np.roll(np.roll(cv2.dilate(t, np.ones((9, 9), np.uint8)), 4, 0), 4, 1)
        k = ring & ~t.astype(bool); out[k] = a[k].astype(np.uint8); ring &= ~k
    return out
_s = {}
def sil(a):
    """한 판의 사진 더미 윤곽 = 굵은 흰 테두리(아랫단)와 이어진 흰 선 덩어리의 바깥 윤곽을 채운 것"""
    lum = a.mean(2); sat = a.max(2) - a.min(2)
    w = ((lum > 165) & (sat < 60)).astype(np.uint8); w[:, :385] = 0; w[:120] = 0
    thick = cv2.morphologyEx(w, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    n_, lab = cv2.connectedComponents(cv2.morphologyEx(w, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)))
    o = np.zeros(w.shape, np.uint8)
    for i in np.unique(lab[thick > 0]):
        if i == 0 or (thick[lab == i]).sum() < 150: continue
        c, _ = cv2.findContours((lab == i).astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); cv2.drawContours(o, c, -1, 1, -1)
    return cv2.morphologyEx(o, cv2.MORPH_OPEN, np.ones((7, 7), np.uint8)).astype(bool)      # 붙은 글자 획 떼기
def shift(a, dx, dy):
    """다른 판 그림을 영어판 좌표로: 결과[y,x] = a[y+dy,x+dx]"""
    return cv2.warpAffine(a, np.float32([[1, 0, -dx], [0, 1, -dy]]), (640, 480), flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_REPLICATE)
def stack(n):
    """(사진 더미 윤곽, 글자 없는 사진 화소, 위치 목록, 판별 윤곽) — 세 언어판을 사진에 맞춰 겹친 다수결(12-17 3판)
    ★원본은 세 판 모두 사진이 거의 온전하다. 예전 판은 얇은 흰 테두리를 글자로 오판해 우리가 지웠던 것"""
    if n in _s: return _s[n]
    en = ci('en', n).astype(np.uint8); s0 = sil(en.astype(np.int16)); ys, xs = np.nonzero(s0)
    if len(ys) == 0: _s[n] = (s0, en, [], []); return _s[n]
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1; ty = y0 + (y1 - y0) // 3
    tpl = en[ty:y1, x0:x1]; tm = np.repeat(s0[ty:y1, x0:x1, None].astype(np.uint8), 3, 2)
    S = [s0]; I = [en]; off = []
    for l in ('fr', 'jp'):
        a = ci(l, n).astype(np.uint8); best = None
        for yy in range(max(ty - 60, 0), min(ty + 61, 480 - (y1 - ty) + 1)):
            for xx in range(max(x0 - 12, 0), min(x0 + 13, 640 - (x1 - x0) + 1)):
                d = np.abs(a[yy:yy + y1 - ty:4, xx:xx + x1 - x0:4].astype(int) - tpl[::4, ::4])[tm[::4, ::4] > 0].mean()
                if best is None or d < best[0]: best = (d, xx - x0, yy - ty)
        off.append((l, round(float(best[0]), 1), best[1], best[2]))
        if best[0] > 8: continue
        S.append(shift(sil(a.astype(np.int16)).astype(np.uint8), best[1], best[2]).astype(bool)); I.append(shift(a, best[1], best[2]))
    k = len(S); m = (np.sum(S, 0) >= (2 if k > 1 else 1))
    px = np.median(np.stack(I), 0) if k == 3 else (np.minimum(I[0], I[1]) if k == 2 else en)
    _s[n] = (m, px.astype(np.uint8), off, S); return _s[n]
if __name__ == '__main__':
    os.makedirs(W('plate'), exist_ok=True); os.makedirs(W('mask'), exist_ok=True)
    names = sorted(os.path.basename(f) for f in glob.glob(W('en', '*.png')))
    todo = [a + '.png' for a in sys.argv[1:]] or names
    for n in todo:
        p, M, R = plate(n, names)
        Image.fromarray(p).save(W('plate', n))
        v = np.zeros(M.shape + (3,), np.uint8); v[M] = (0, 160, 0); v[R] = (255, 0, 0)
        Image.fromarray(v).save(W('mask', n))
        print(n, '지움', int(M.sum()), '덧칠', int(R.sum()))
