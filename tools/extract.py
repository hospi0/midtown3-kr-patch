# -*- coding: utf-8 -*-
r"""미국판 english.pus 두 개 → data/en_master.tsv + my files/tsv/mm3_NNN.tsv(18KB 단위, 하스피 규칙)
id = L1_0000(Locale) / L2_0000(Locale2) · 열: id, SID, EN, KO"""
import sys, os, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pus import parse
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def load():
    z = zipfile.ZipFile(os.path.join(ROOT, 'work', 'usa', 'Data_hd.zip'))
    rows = []
    for tag, loc in (('L1', 'Locale'), ('L2', 'Locale2')):
        sids = [s.decode('ascii') for s in z.read('Menu/%s/language.hdt' % loc).split(b'\0')[:-1]]
        sp, out = parse(z.read('Menu/%s/english.pus' % loc))
        assert len(sids) == len(out), (loc, len(sids), len(out))
        for i, (sid, (st, p)) in enumerate(zip(sids, out)):
            rows.append(('%s_%04d' % (tag, i), sid, ''.join(chr(a << 8 | b) for a, b in p)))
    return rows
def write_split(rows, outdir, stem, limit=18 * 1024):
    head = 'id\tSID\tEN\tKO\n'; files = []; cur = head
    for r in rows:
        line = '%s\t%s\t%s\t\n' % r
        if len((cur + line).encode('utf-8')) > limit:
            files.append(cur); cur = head
        cur += line
    if cur != head: files.append(cur)
    for i, t in enumerate(files, 1):
        open(os.path.join(outdir, '%s_%03d.tsv' % (stem, i)), 'w', encoding='utf-8', newline='\n').write(t)
    return len(files)
if __name__ == '__main__':
    rows = load()
    for r in rows: assert '\t' not in r[2] and '\n' not in r[2]
    with open(os.path.join(ROOT, 'data', 'en_master.tsv'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('id\tSID\tEN\n'); f.writelines('%s\t%s\t%s\n' % r for r in rows)
    live = [r for r in rows if r[2].strip()]
    n = write_split(live, os.path.join(ROOT, 'my files', 'tsv'), 'mm3')
    print('전체', len(rows), '빈 줄 뺀', len(live), '파일', n, '글자', sum(len(r[2]) for r in live))
