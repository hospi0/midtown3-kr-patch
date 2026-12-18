# -*- coding: utf-8 -*-
"""커리어 54장 사진 부분 모음판: python tools/plate_sheet.py <plate|ko|sil> → work/preview/사진부분_<종류>_0·1.png"""
import sys, os, glob, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image, ImageDraw
import plate as P
k = sys.argv[1]; ns = sorted(os.path.basename(f)[:-4] for f in glob.glob(P.W('en', '*_Career_*.png'))); W, H = 250, 290
for p in range(2):
    sh = Image.new('RGB', (W * 9, H * 3)); d = ImageDraw.Draw(sh)
    for i, n in enumerate(ns[p * 27:p * 27 + 27]):
        if k == 'sil':
            S, PX, off, _ = P.stack(n + '.png'); v = P.ci('en', n + '.png').astype(np.uint8).copy()
            c, _ = cv2.findContours(S.astype(np.uint8), cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE); cv2.drawContours(v, c, -1, (255, 0, 255), 1); im = Image.fromarray(v); print(p * 27 + i, n, off)
        else: im = Image.open(P.W(k, n + '.png')).convert('RGB')
        x, y = (i % 9) * W, (i // 9) * H; sh.paste(im.crop((390, 160, 640, 450)), (x, y)); d.text((x + 3, y + 275), '%d %s' % (p * 27 + i, n.replace('_Career_', '_')), fill=(255, 255, 0))
    sh.save(os.path.join(P.ROOT, 'work', 'preview', '사진부분_%s_%d.png' % (k, p)))
