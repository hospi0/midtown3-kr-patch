# -*- coding: utf-8 -*-
r"""이름 표기 전수 검사(12-17, 하스피 «번역 이름표기 왜 확인안했어»)
영어 원문 고유명사(문장 첫 단어 아닌 대문자 낱말·이어진 대문자 낱말 묶음) → 그 원문이 든 줄의 한글 낱말 중 «같이 나오는 비율»이 높은 것 = 표기 후보
python tools/name_survey.py [번역 TSV 폴더/파일…]"""
import sys, os, re, glob, collections, math
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def rows(paths):
    R = []
    for p in paths:
        for f in (sorted(glob.glob(os.path.join(p, '*.tsv'))) if os.path.isdir(p) else [p]):
            for l in open(f, encoding='utf-8-sig').read().splitlines()[1:]:
                r = l.split('\t')
                if len(r) >= 4 and r[3].strip(): R.append((r[0], r[2], r[3]))
    return R
STOP = set('I A The You Your We Our He She It They My Me Mr Mrs Ok OK Oh Hey Yes No Don Can Get Go Do Is Are And But So If Now This That What Who Where When Why How Good Well Ah Ha Hee Wow Let Just All Take Drive Pick Deliver Bring Find Force Stay Keep Follow Watch Be Ok Okay Not Time Here There Hurry Come Look Make Stop'.split())
if __name__ == '__main__':
    R = rows(sys.argv[1:] or [os.path.join(ROOT, 'data', 'ko', 'mm3_ko.tsv')])
    names = collections.Counter()
    for i, e, k in R:
        body = re.sub(r'^[^:]{1,30}: ', '', e)
        for m in re.finditer(r"(?<![.!?] )(?<!^)\b((?:Mr\.|Mrs\.|Dr\.)?\s?[A-Z][a-z]+(?:[A-Z][a-z]+)*(?:\s(?:[A-Z][a-z]+|D\.C\.))*)", body):
            n = m.group(1).strip()
            if n.split()[0] in STOP: continue
            names[n] += 1
        sp = re.match(r'^([^:]{1,30}): ', e)
        if sp: names['[화자] ' + sp.group(1)] += 1
    kall = collections.Counter(w for i, e, k in R for w in set(re.findall(r'[가-힣]{2,}', k)))
    N = len(R)
    for n, c in names.most_common():
        if c < 2: continue
        key = n.replace('[화자] ', '')
        hit = [k for i, e, k in R if key in e]
        if not hit: continue
        cc = collections.Counter(w for k in hit for w in set(re.findall(r'[가-힣]{2,}', k)))
        sc = sorted(((v / len(hit)) * math.log(N / kall[w]), w, v) for w, v in cc.items() if v >= 1 and kall[w] < N * 0.2)
        top = [(w, v) for s, w, v in sorted(sc, reverse=True)[:5]]
        print('%-28s %3d  %s' % (n, len(hit), top))
