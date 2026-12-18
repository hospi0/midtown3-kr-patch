# -*- coding: utf-8 -*-
r"""Midtown Madness 3 (미국판) 한글 빌드(2026-12-17)
  python tools/build.py [출력 ISO]   — 출력 없으면 work/build/ 에 파일만
입력: data/ko/*.tsv(id, SID, EN, KO) · 원본 = work/usa/{Data_hd.zip, Data_dvd.zip, default.xbe} + 미국판 ISO
- 번역문: 부호 뒤 공백 삭제·«...»→«…»(전역 규칙) · %1/%2 개수 같음 · 글꼴 밖 글자 = 빌드 실패
- english.pus 두 개에 한글 · 글꼴 6벌(fg*·abitalic22·impact*) = 원본 라틴 + 한글
- default.xbe: XGetLanguage(0x83B7F) → 항상 1(영어 자리 = 한글) + .text SHA1
- Data_hd.zip: 하드(Z:\Data) 복사본은 크기·시각만 비교(0x1EFB62) → 빌드마다 예전과 다른 크기(주석 채움, data/hd_sizes.json)"""
import os, sys, re, glob, json, struct, hashlib, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pus, font, zippatch, xbe as XB
from xiso import Xiso, entry_offsets
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = lambda *p: os.path.join(ROOT, *p)
USA_ISO = r'D:\hospi\My Documents\한글패치\xbox\xbox\Midtown Madness 3 (USA).xiso.iso'
USA_MD5 = 'c2011e795ede8d58acea5ac651c24100'
PUNCT = ',.!?:;)]}\'"~、。，．！？：；）］｝」』】〉》”’…‥・·～〜♪♥'
def squeeze(t):
    t = t.replace('...', '…')
    return re.sub('([' + re.escape(PUNCT) + '])[ 　](?![ 　])', r'\1', t)
def load_ko():
    en = {}; order = []
    for l in open(J('data', 'en_master.tsv'), encoding='utf-8').read().split('\n')[1:]:
        if l: i, sid, e = l.split('\t'); en[i] = (sid, e); order.append(i)
    ko = {}; errs = []
    for f in sorted(glob.glob(J('data', 'ko', '*.tsv'))):
        for n, l in enumerate(open(f, encoding='utf-8').read().split('\n')[1:], 2):
            if not l.strip(): continue
            r = l.split('\t')
            if len(r) != 4: errs.append('%s:%d 열 수 %d' % (os.path.basename(f), n, len(r))); continue
            i, sid, e, k = r
            if i not in en or en[i] != (sid, e): errs.append('%s:%d id·원문 불일치 %s' % (os.path.basename(f), n, i)); continue
            if not k.strip(): continue
            k = squeeze(k.strip())
            for tok in ('%1', '%2'):
                if e.count(tok) != k.count(tok): errs.append('%s %s 개수 다름: %s' % (i, tok, k))
            if i in ko and ko[i] != k: errs.append('%s 번역 두 번(다름)' % i)
            ko[i] = k
    assert not errs, '\n'.join(errs)
    return en, order, ko
def load_tgas():
    """work/load/ko/<이름>.png → LoadingScreens/English/… TGA(원본 머리·꼬리·화소 순서 그대로, 화소만)"""
    import zipfile, numpy as np
    from PIL import Image
    # ★로딩 그림에도 번역문(제목·설명)이 박힌다 → 빌드마다 지금 번역으로 전부 다시 그림(글만 고치고 그림을 빠뜨려 «마그니피코» 남음, 12-17)
    import load_render
    for f in sorted(glob.glob(J('work', 'load', 'plate', '*.png'))):
        w = load_render.render(os.path.basename(f)[:-4]); assert not w, (f, w)
    v = zipfile.ZipFile(J('work', 'usa', 'Data_dvd.zip')); out = {}
    for n in v.namelist():
        p = n.split('/')
        if not (len(p) >= 3 and p[0].lower() == 'loadingscreens' and p[1].lower() == 'english' and n.lower().endswith('.tga')): continue
        k = '_'.join(p[2:]).rsplit('.', 1)[0]
        src = J('work', 'load', 'ko', k + '.png')
        assert os.path.exists(src), ('로딩 그림 없음', k)
        d = bytearray(v.read(n)); assert d[2] == 2 and d[16] == 24 and d[12:16] == bytes.fromhex('8002e001')
        a = np.array(Image.open(src).convert('RGB'))
        if not d[17] & 0x20: a = a[::-1]
        off = 18 + d[0]; d[off:off + 640 * 480 * 3] = a[:, :, ::-1].tobytes()
        out[n] = bytes(d)
    assert len(out) == 120, len(out)
    return out
def main(out_iso=None):
    en, order, ko = load_ko()
    os.makedirs(J('work', 'build'), exist_ok=True)
    # 1) 글
    loc = {'L1': [], 'L2': []}
    for i in order: loc[i[:2]].append(ko.get(i, en[i][1]))
    chars = set(''.join(loc['L1'] + loc['L2'])) - {' '}
    hd_repl = {}
    for tag, nm in (('L1', 'Locale'), ('L2', 'Locale2')):
        b = pus.build(loc[tag], 0); assert pus.strings_of(b) == loc[tag]
        hd_repl['Menu/%s/english.pus' % nm] = b
    # 2) 글꼴(모든 벌이 번역 글자 전부를 가짐 — 없으면 font.build 가 실패)
    dvd_repl = {}
    for f in font.FONTSET:
        dif, cd, a = font.build(f, chars)    # 2배 텍스처(build2)는 효과 없음: 메뉴는 640×480 으로 그려 키움(12-17 실기)
        hd_repl['Menu/Font/%s.dif' % f] = dif; dvd_repl['Menu/Font/%s.cdds' % f] = cd
        have = {int(l.split(b'\t')[0]) for l in dif.split(b'\r\n')[8:] if l.count(b'\t') == 8}
        miss = sorted({c for c in ''.join(loc['L1'] + loc['L2']) if ord(c) not in have and c != ' '})
        assert not miss, ('글꼴에 없는 글자', f, miss[:20])
        print('글꼴', f, a.shape, len(cd))
    # 3) zip
    hf = J('data', 'hd_sizes.json'); hist = json.load(open(hf)) if os.path.exists(hf) else []
    # ★zip 주석 금지: 게임 zip 읽기는 «끝 22바이트 = 목차 끝 기록» 가정(주석 1바이트로 크래시, 12-17) → 채움 파일 항목으로 크기 바꿈
    used = set(hist) | {os.path.getsize(J('work', 'usa', 'Data_hd.zip'))}
    pad = 0
    while True:
        hd = zippatch.rebuild(J('work', 'usa', 'Data_hd.zip'), hd_repl, add={'kr_pad.bin': b'\0' * pad})
        if len(hd) not in used: break
        pad += 1
    hist.append(len(hd)); json.dump(hist, open(hf, 'w'))
    dvd_repl.update(load_tgas())
    dvd = zippatch.rebuild(J('work', 'usa', 'Data_dvd.zip'), dvd_repl)
    # 4) xbe
    b = bytearray(XB.D); t = None
    hp = struct.unpack_from('<I', b, 0x120)[0] - XB.BASE
    for k in range(struct.unpack_from('<I', b, 0x11C)[0]):
        o = hp + 0x38 * k; nm = struct.unpack_from('<I', b, o + 0x14)[0] - XB.BASE
        if bytes(b[nm:b.index(0, nm)]) == b'.text': t = o
    o = XB.v2f(0x83B7F); assert b[o:o + 6] == bytes.fromhex('558bec515 16a'.replace(' ', '')), b[o:o + 6].hex()
    b[o:o + 6] = bytes.fromhex('b801000000c3')
    ra, rs = struct.unpack_from('<II', b, t + 12)
    b[t + 0x24:t + 0x38] = hashlib.sha1(struct.pack('<I', rs) + bytes(b[ra:ra + rs])).digest()
    c = struct.unpack_from('<I', b, 0x118)[0] - struct.unpack_from('<I', b, 0x104)[0]   # 인증서 지역 1(북미) → 7(전 지역, 12-18 · 세가 GT 온라인과 같음)
    assert struct.unpack_from('<I', b, c + 0xA0)[0] == 1; struct.pack_into('<I', b, c + 0xA0, 7)
    files = {'Data\\Data_hd.zip': hd, 'Data\\Data_dvd.zip': dvd, 'default.xbe': bytes(b)}
    import movsub                                    # 자막 구운 동영상(tools/movsub.py → work/movie/out) 21편
    for n, path in movsub.MOVIES.items():
        f = J('work', 'movie', 'out', n + '.bik'); assert os.path.exists(f), '⛔ 동영상 안 구워짐: ' + n
        files[path] = open(f, 'rb').read()
    for k, v in files.items(): open(J('work', 'build', k.split('\\')[-1]), 'wb').write(v)
    print('번역', len(ko), '줄 · 한글 글자', len({c for c in chars if '가' <= c <= '힣'}), '· Data_hd', len(hd), '(채움 %d)' % pad, '· Data_dvd', len(dvd))
    if out_iso: build_iso(files, out_iso)
def build_iso(files, dst):
    """원본 ISO 사본 끝에 바뀐 파일을 붙이고 폴더 항목(시작 섹터·크기)만 고침"""
    src = USA_ISO; assert os.path.abspath(src) != os.path.abspath(dst)
    x = Xiso(src); E = entry_offsets(x); F = x.files()
    size = os.path.getsize(src); shutil.copyfile(src, dst); end = size
    with open(dst, 'r+b') as f:
        for path, new in files.items():
            eo = E[path]
            f.seek(end); f.write(new + b'\0' * (-len(new) % 2048))
            f.seek(eo + 4); f.write(struct.pack('<II', end // 2048, len(new)))
            end += len(new) + (-len(new) % 2048)
    b = Xiso(dst).files()
    with open(dst, 'rb') as f:
        for path, new in files.items():
            o, n = b[path]; f.seek(o); assert f.read(n) == new, path
    print('ISO', dst, os.path.getsize(dst))
if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else None)
