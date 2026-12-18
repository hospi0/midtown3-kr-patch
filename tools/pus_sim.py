# -*- coding: utf-8 -*-
r"""게임 PUS 복호 흉내(0x158C30 빠른 표 만들기 · 0x158D45 복호 · 0x4FC03/2D/83 비트 읽기) — 명령 그대로"""
import struct
def build_table(tree, lim, bits=10):
    tab = [0] * (1 << bits)
    def rec(lim, bits, depth, node, code):
        while True:
            if node >= lim:
                cl = bits - depth; n = 1 << cl; v = (depth << 12) | (node - lim)
                c = code << cl
                for k in range(n): tab[c + k] = v & 0xffff
                return
            if depth == bits:
                tab[code] = (((bits + 1) << 12) | node) & 0xffff; return
            e = tree[node]; depth += 1; node += 1; code <<= 1
            rec(lim, bits, depth, node + (e & 0xffff), code)
            node += e >> 16; code += 1
    rec(lim, bits, 0, 0, 0)
    return tab
class BR:
    def __init__(s, d, off): s.d = d; s.p = off; s.buf = struct.unpack_from('<I', d, off)[0]; s.p += 4; s.left = 32
    def _w(s):
        w = struct.unpack_from('<I', s.d, s.p)[0] if s.p + 4 <= len(s.d) else 0; s.p += 4; return w
    def bit(s):
        s.left -= 1
        if s.left >= 0:
            b = (s.buf >> 31) & 1; s.buf = (s.buf << 1) & 0xffffffff; return b
        # 0x4FC45: 새 워드
        w = s._w(); s.left = 31; b = (w >> 31) & 1; s.buf = (w << 1) & 0xffffffff; return b
    def get(s, n):
        v = 0
        for _ in range(n): v = (v << 1) | s.bit()
        return v
def decode(br, st, tree, tab, nsym_arg=0x100, bits=10):
    """st = [avail, window] · 0x158D45"""
    mask = (1 << bits) - 1
    if st[0] < bits:
        st[1] |= br.get(bits - st[0])
    st[0] = bits
    e = tab[st[1] & mask]; ln = e >> 12; val = e & 0xfff
    if ln > bits:
        ln = bits; lim = nsym_arg - 1
        while val < lim:
            n = tree[val]; val += 1
            val += (n >> 16) if br.bit() else (n & 0xffff); ln += 0   # 추가 비트는 스트림에서 바로
        val -= lim
    st[1] = (st[1] << ln) & 0xffffffff; st[0] -= ln
    return val
def strings(d):
    sp = d[4]; nb = struct.unpack_from('<I', d, 8)[0]
    T0 = struct.unpack_from('<255I', d, 0xC); T1 = struct.unpack_from('<255I', d, 0x408); T3 = struct.unpack_from('<256I', d, 0x804)
    tb0 = build_table(T0, 0xff); tb1 = build_table(T1, 0xff); tb3 = build_table(T3, 0x100)
    br = BR(d, 0xC04); st = [0, 0]; out = []; used = 0
    # 소비 비트 수는 흉내에서 셈하기 어려워 문자열 개수로 끝냄(호출자가 기대 개수 줌)
    return br, st, (T0, T1, T3, tb0, tb1, tb3, sp)
def decode_all(d, count):
    br, st, (T0, T1, T3, tb0, tb1, tb3, sp) = strings(d); out = []
    for _ in range(count):
        s = decode(br, st, T3, tb3); cs = []
        while s != 0x100:
            x = decode(br, st, T0 if s == sp else T1, tb0 if s == sp else tb1); cs.append(chr(s << 8 | x))
            s = decode(br, st, T3, tb3)
        out.append(''.join(cs))
    return out
