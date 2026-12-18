# -*- coding: utf-8 -*-
r"""받은 번역 TSV 검사(읽기만): python tools/trcheck.py <폴더>
형식·ID·원문 대조 · 빠진 줄 · 토큰(%1 %2) · 글꼴 밖 글자 · 남은 영어 · 화자 이름표 표기 통일"""
import sys, os, glob, re, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def master():
    en = {}
    for l in open(os.path.join(ROOT, 'data', 'en_master.tsv'), encoding='utf-8').read().split('\n')[1:]:
        if l: i, s, e = l.split('\t'); en[i] = (s, e)
    return en
def read(folder):
    rows = {}; errs = []
    for f in sorted(glob.glob(os.path.join(folder, '*.tsv'))):
        t = open(f, encoding='utf-8-sig').read().replace('\r\n', '\n')
        for n, l in enumerate(t.split('\n')[1:], 2):
            if not l.strip(): continue
            r = l.split('\t')
            if len(r) != 4: errs.append('%s:%d 열 %d: %s' % (os.path.basename(f), n, len(r), l[:60])); continue
            if r[0] in rows: errs.append('%s:%d id 겹침 %s' % (os.path.basename(f), n, r[0]))
            rows[r[0]] = (r[1], r[2], r[3], os.path.basename(f))
    return rows, errs
if __name__ == '__main__':
    en = master(); rows, errs = read(sys.argv[1])
    live = {i for i, (s, e) in en.items() if e.strip()}
    for i, (s, e, k, f) in rows.items():
        if i not in en: errs.append('%s 없는 id %s' % (f, i)); continue
        if en[i] != (s, e): errs.append('%s %s 원문 다름' % (f, i))
    print('형식·대조 오류', len(errs)); [print('  ', x) for x in errs[:20]]
    miss = sorted(live - set(rows)); empty = sorted(i for i in live & set(rows) if not rows[i][2].strip())
    print('빠진 줄', len(miss), miss[:15]); print('빈 번역', len(empty), empty[:15])
    tok = [i for i, (s, e, k, f) in rows.items() if any(e.count(t) != k.count(t) for t in ('%1', '%2', '\\n'))]
    print('토큰 개수 다름', len(tok), [(i, rows[i][2]) for i in tok[:10]])
    ok = set(chr(c) for c in range(32, 127)) | {'…', '–', '·', 'é', 'ö'}
    bad = collections.Counter()
    for i, (s, e, k, f) in rows.items():
        for c in k:
            if not ('가' <= c <= '힣' or c in ok): bad[c] += 1
    print('글꼴 밖 글자', dict(bad.most_common(40)))
    lat = [(i, k) for i, (s, e, k, f) in rows.items() if re.search(r'[A-Za-z]{3,}', k)]
    lw = collections.Counter(w for i, k in lat for w in re.findall(r'[A-Za-z][A-Za-z\-\']{2,}', k))
    print('번역 속 영어 낱말', len(lat), lw.most_common(60))
    sp = collections.defaultdict(collections.Counter)
    for i, (s, e, k, f) in rows.items():
        m = re.match(r'^([A-Z][\w\.\' ]{1,25}): ', e); n = re.match(r'^([^:：]{1,20})[:：]', k)
        if m: sp[m.group(1)][n.group(1).strip() if n else '(없음)'] += 1
    print('화자 이름표(영어 → 한글 표기 수)')
    for a, c in sorted(sp.items(), key=lambda x: -sum(x[1].values())): print('  %-22s %s' % (a, dict(c.most_common())))
