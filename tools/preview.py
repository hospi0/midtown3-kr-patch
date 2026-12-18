# -*- coding: utf-8 -*-
r"""빌드 결과(work/build zip 두 개)의 글꼴·글을 다시 풀어 찍는 검산 미리보기(게임 그리기 흉내: 전진 = A+B+C)"""
import os, sys, io, zipfile
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cdds, pus
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def built_font(name):
    h = zipfile.ZipFile(os.path.join(ROOT, 'work/build/Data_hd.zip')); v = zipfile.ZipFile(os.path.join(ROOT, 'work/build/Data_dvd.zip'))
    L = h.read('Menu/Font/%s.dif' % name).decode('latin1').split('\r\n'); n = int(L[7])
    G = {}
    for x in L[8:8 + n]:
        r = x.split('\t'); G[int(r[0])] = [int(float(t)) for t in r[1:]]
    raw, _ = cdds.unpack(v.read('Menu/Font/%s.cdds' % name))
    im = np.array(Image.open(io.BytesIO(raw)).convert('RGBA'))[:, :, 2]
    return G, im, int(L[5])
def line(cv, x, y, text, F, color=(255, 255, 255)):
    G, im, lh = F
    for ch in text:
        A, B, C, top, x0, y0, x1, y1 = G[ord(ch)]
        bm = im[y0:y1, x0:x1]
        if bm.size:
            X, Y = x + A, y - top; a = bm[:, :, None] / 255.0
            cv[Y:Y + bm.shape[0], X:X + bm.shape[1]] = cv[Y:Y + bm.shape[0], X:X + bm.shape[1]] * (1 - a) + np.array(color) * a
        x += A + B + C
    return x
def strings():
    h = zipfile.ZipFile(os.path.join(ROOT, 'work/build/Data_hd.zip'))
    return pus.strings_of(h.read('Menu/Locale/english.pus')), pus.strings_of(h.read('Menu/Locale2/english.pus'))
def wrap(text, F, width):
    G = F[0]; out = []; cur = ''
    for w in text.split(' '):
        t = (cur + ' ' + w) if cur else w
        if sum(sum(G[ord(c)][:3]) for c in t) > width and cur: out.append(cur); cur = w
        else: cur = t
    return out + [cur]
