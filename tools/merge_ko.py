# -*- coding: utf-8 -*-
r"""data/ko_src(하스피 번역 원본 사본) → data/ko/mm3_ko.tsv · 승인된 고침만 적용(12-17 하스피 «제안대로»)
1) 파리 구급차 일자리(P_CR_16~18) 고용주 «반장:» → «팀장:»  2) P_CR_13 고용주 «반장:» → «사장:»  3) «D.C.» → «DC»"""
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import trcheck
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows, errs = trcheck.read(os.path.join(ROOT, 'data', 'ko_src')); assert not errs, errs
en = trcheck.master(); n = {'팀장': 0, '사장': 0, 'DC': 0}
out = ['id\tSID\tEN\tKO']
for i in sorted(rows, key=lambda x: (x[:2], int(x[3:]))):
    s, e, k, f = rows[i]
    if re.match(r'SID_P_CR_1[678]_EM_', s) and k.startswith('반장:'): k = '팀장:' + k[3:]; n['팀장'] += 1
    if re.match(r'SID_P_CR_13_EM_', s) and k.startswith('반장:'): k = '사장:' + k[3:]; n['사장'] += 1
    if 'D.C.' in k: k = k.replace('D.C.', 'DC'); n['DC'] += 1
    if '왕부자' in k: k = k.replace('왕부자', '베리웰시'); n['베리웰시'] = n.get('베리웰시', 0) + 1   # 12-17 하스피 «베리웰시»
    out.append('\t'.join((i, s, e, k)))
open(os.path.join(ROOT, 'data', 'ko', 'mm3_ko.tsv'), 'w', encoding='utf-8', newline='\n').write('\n'.join(out) + '\n')
print('줄', len(out) - 1, '고침', n)
