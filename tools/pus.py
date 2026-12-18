# -*- coding: utf-8 -*-
r"""Midtown Madness 3 PUS 언어 스트림 복호(2026-12-17, default.xbe 0x11BB0F·0x158D45 기준)
머리: 'PUS0' · u8 특수 상위값(+4) · 3B · u32 전체 비트 수(+8)
나무 3개(u32 노드 = 왼쪽 상대 lo16 | 오른쪽 상대 hi16): T0 @0xC(255 노드) · T1 @0x408 · T3 @0x804(0x400)
비트열 @0xC04: u32 LE 워드, 최상위 비트부터. 노드 i 읽고 i+=1; 비트 1 → hi16, 0 → lo16 더함; i>=255 면 기호 = i-255.
문자열 = S=T3 · while S!=256: X = (T0 if S==특수 else T1) · S=T3"""
import struct
class Bits:
    def __init__(s, d, off): s.d=d; s.off=off; s.pos=0
    def bit(s):
        w=struct.unpack_from('<I', s.d, s.off+(s.pos>>5)*4)[0]
        b=(w>>(31-(s.pos&31)))&1; s.pos+=1; return b
def sym(bs, tree, lim=255):
    i=0
    while i<lim:
        n=tree[i]; i+=1
        i+= (n>>16) if bs.bit() else (n&0xffff)
    return i-lim
def parse(d):
    assert d[:4]==b'PUS0'
    sp=d[4]; nbits=struct.unpack_from('<I',d,8)[0]
    T0=struct.unpack_from('<255I',d,0xC); T1=struct.unpack_from('<255I',d,0xC+0x3FC); T3=struct.unpack_from('<256I',d,0xC+0x7F8)
    bs=Bits(d,0xC+0x7F8+0x400); out=[]
    while bs.pos<nbits:
        st=bs.pos; pairs=[]; S=sym(bs,T3,256)
        while S!=256:
            X=sym(bs, T0 if S==sp else T1); pairs.append((S,X)); S=sym(bs,T3,256)
        out.append((st,pairs))
    return sp,out
if __name__=='__main__':
    import sys,zipfile
    z=zipfile.ZipFile(sys.argv[1]); d=z.read(sys.argv[2])
    sp,out=parse(d); print('특수',hex(sp),'문자열',len(out))
    for st,p in out[:int(sys.argv[3]) if len(sys.argv)>3 else 30]:
        print(st, repr(''.join(chr(s<<8|x) for s,x in p))[:100])

# ---------------- 만들기(2026-12-17) ----------------
import heapq
def _lengths(freq, maxlen):
    """길이 제한 허프만 부호 길이(패키지-머지)"""
    syms = sorted(s for s in freq if freq[s] > 0)
    if len(syms) == 1: return {syms[0]: 1}
    items = sorted((freq[s], (s,)) for s in syms)
    pk = list(items)
    for _ in range(maxlen - 1):
        pairs = [(pk[i][0] + pk[i+1][0], pk[i][1] + pk[i+1][1]) for i in range(0, len(pk) - 1, 2)]
        pk = sorted(items + pairs, key=lambda x: x[0])
    L = {s: 0 for s in syms}
    for w, ss in pk[:2 * len(syms) - 2]:
        for s in ss: L[s] += 1
    return L
def _canon(L):
    """정준 부호 {기호: (길이, 값)}"""
    code = 0; prev = 0; out = {}
    for s in sorted(L, key=lambda s: (L[s], s)):
        code <<= (L[s] - prev); prev = L[s]; out[s] = (L[s], code); code += 1
    return out
def _tree(codes, lim, nnodes):
    """부호 → 게임 나무 배열(노드 i 자식 = i+1+상대). 앞선 노드가 부모, 자식은 뒤(BFS)"""
    root = {}
    for s, (l, c) in codes.items():
        n = root
        for k in range(l - 1, -1, -1):
            b = (c >> k) & 1
            if k == 0: n[b] = ('leaf', s)
            else: n = n.setdefault(b, {})
    order = [root]; idx = {id(root): 0}; q = [root]
    while q:
        n = q.pop(0)
        for b in (0, 1):
            ch = n[b]
            if isinstance(ch, dict): idx[id(ch)] = len(order); order.append(ch); q.append(ch)
    assert len(order) <= nnodes and len(order) <= lim
    arr = [0] * nnodes
    for i, n in enumerate(order):
        v = []
        for b in (0, 1):
            ch = n[b]; tgt = (lim + ch[1]) if isinstance(ch, tuple) else idx[id(ch)]
            off = tgt - i - 1; assert 0 <= off < 0x10000; v.append(off)
        arr[i] = v[0] | (v[1] << 16)
    return arr
def build(strings, special=0):
    """문자열 목록 → PUS 바이트. T3 부호는 10비트 이하(게임 느린 길 한계 0xFF 문제 회피)"""
    f3 = {}; f0 = {}; f1 = {}
    for s in strings:
        for ch in s:
            o = ord(ch); assert o < 0x10000; hi, lo = o >> 8, o & 0xff
            f3[hi] = f3.get(hi, 0) + 1
            d = f0 if hi == special else f1; d[lo] = d.get(lo, 0) + 1
        f3[256] = f3.get(256, 0) + 1
    for d in (f0, f1):
        if not d: d[0] = 1
        if len(d) == 1: d[(next(iter(d)) + 1) & 0xff] = 1
    C3 = _canon(_lengths(f3, 10)); C0 = _canon(_lengths(f0, 24)); C1 = _canon(_lengths(f1, 24))
    T3 = _tree(C3, 256, 256); T0 = _tree(C0, 255, 255); T1 = _tree(C1, 255, 255)
    bits = []
    def put(c):
        l, v = c
        for k in range(l - 1, -1, -1): bits.append((v >> k) & 1)
    for s in strings:
        for ch in s:
            o = ord(ch); hi, lo = o >> 8, o & 0xff
            put(C3[hi]); put((C0 if hi == special else C1)[lo])
        put(C3[256])
    nb = len(bits); bits += [0] * (-nb % 32)
    words = [int(''.join(map(str, bits[i:i+32])), 2) for i in range(0, len(bits), 32)]
    return (b'PUS0' + bytes([special, 0, 0, 0]) + struct.pack('<I', nb) +
            struct.pack('<255I', *T0) + struct.pack('<255I', *T1) + struct.pack('<256I', *T3) +
            struct.pack('<%dI' % len(words), *words))
def strings_of(d):
    sp, out = parse(d); return [''.join(chr(a << 8 | b) for a, b in p) for st, p in out]
