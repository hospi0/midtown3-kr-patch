# -*- coding: utf-8 -*-
r"""default.xbe 호출처 찾기(E8 rel32): python tools/xref.py 0x7ab70 …"""
import re, struct, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import xbe
def callers(t):
    out = []
    for v, vs, ra, rs in xbe.SECS[:3]:
        D = xbe.D
        for m in re.finditer(b'\xe8', D[ra:ra + rs]):
            o = ra + m.start(); src = v + m.start()
            if src + 5 + struct.unpack_from('<i', D, o + 1)[0] == t: out.append(src)
    return out
if __name__ == '__main__':
    for a in sys.argv[1:]:
        t = int(a, 16); print(hex(t), [(hex(c), hex(xbe.func_start(c))) for c in callers(t)])
