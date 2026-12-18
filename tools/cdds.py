# -*- coding: utf-8 -*-
r"""Midtown Madness 3 .cdds(압축 DDS) 풀기(2026-12-17, default.xbe 0xD8134·0xBC13A 기준)
비트열 = u32 LE 워드 최상위 비트부터(0x4FC03). 고정 허프만 나무(노드 0x1FF개, u32 = 왼 lo16 | 오른 hi16 상대)는 xbe 에 박혀 있음.
기호 <256 = 글자, ≥256: x=기호-256 → 64바이트 고리 창에서 거리 (x>>3)+1, 길이 (x&7)+2.
머리 4+0x7C B = 나무 0x377A58, 나머지 = FourCC 별 나무 0x375A58+(k<<11) (DXT1 k=1, DXT2·3 k=2, DXT4·5 k=3, 그 밖 0)."""
import struct, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xbe
def tree(va): return struct.unpack('<511I', xbe.rd(va, 511*4))
TH = tree(0x377a58)
TF = [tree(0x375a58 + (k << 11)) for k in range(4)]
class Dec:
    def __init__(s, d):
        s.d = d; s.pos = 0; s.ring = bytearray(64); s.w = 0
    def bit(s):
        w = struct.unpack_from('<I', s.d, (s.pos >> 5) * 4)[0]
        b = (w >> (31 - (s.pos & 31))) & 1; s.pos += 1; return b
    def sym(s, T):
        i = 0
        while i < 0x1ff:
            n = T[i]; i += 1
            i += (n >> 16) if s.bit() else (n & 0xffff)
        return i - 0x1ff
    def read(s, T, n):
        out = bytearray()
        while len(out) < n:
            x = s.sym(T)
            if x < 256:
                out.append(x); s.ring[s.w] = x; s.w = (s.w + 1) & 63
            else:
                x -= 256; r = (s.w - (x >> 3) - 1) & 63
                for _ in range((x & 7) + 2):
                    c = s.ring[r]; r = (r + 1) & 63
                    out.append(c); s.ring[s.w] = c; s.w = (s.w + 1) & 63
        return bytes(out)   # 마지막 복사가 n 을 넘으면 잘라 씀(게임도 요청 길이만 꺼냄)
def kind(fourcc):
    return {b'DXT1': 1, b'DXT2': 2, b'DXT3': 2, b'DXT4': 3, b'DXT5': 3}.get(fourcc, 0)
def dds_size(h):
    hgt, wid, pitch, depth, mips = struct.unpack_from('<IIIII', h, 12)
    fl = struct.unpack_from('<I', h, 80)[0]; fcc = h[84:88]; bpp = struct.unpack_from('<I', h, 88)[0]
    mips = max(mips, 1); tot = 0; w, hh = wid, hgt
    caps2 = struct.unpack_from('<I', h, 112)[0]; faces = 6 if caps2 & 0x200 else 1
    for _ in range(mips):
        if fl & 4 and kind(fcc):
            tot += max(1, (w+3)//4) * max(1, (hh+3)//4) * (8 if fcc == b'DXT1' else 16)
        else:
            tot += w * hh * bpp // 8
        w = max(1, w//2); hh = max(1, hh//2)
    return tot * faces
def unpack(d):
    s = Dec(d); h = s.read(TH, 0x80)
    assert h[:4] == b'DDS ', h[:8]
    n = dds_size(h)
    # 게임은 머리 뒤 창 위치를 0 으로 다시 둔다(0xBC104) — 0x80 B 라 이미 0
    body = s.read(TF[kind(h[84:88])], n)
    return h + body, s.pos
if __name__ == '__main__':
    import zipfile
    z = zipfile.ZipFile(sys.argv[1]); d = z.read(sys.argv[2])
    out, pos = unpack(d)
    print(len(d), '→', len(out), '비트', pos, '/', len(d)*8)
    if len(sys.argv) > 3: open(sys.argv[3], 'wb').write(out)

# ---------------- 다시 압축(2026-12-17) ----------------
def codes(T):
    """고정 나무 → {기호: (길이, 값)}"""
    out = {}; st = [(0, 0, 0)]
    while st:
        i, l, c = st.pop()
        if i >= 0x1ff: out[i - 0x1ff] = (l, c); continue
        n = T[i]
        st.append((i + 1 + (n & 0xffff), l + 1, c << 1))
        st.append((i + 1 + (n >> 16), l + 1, (c << 1) | 1))
    return out
CH = codes(TH); CF = [codes(t) for t in TF]
class Enc:
    def __init__(s): s.bits = bytearray(); s.ring = bytearray(64); s.w = 0
    def put(s, c):
        l, v = c
        for k in range(l - 1, -1, -1): s.bits.append((v >> k) & 1)
    def write(s, C, data):
        i = 0; n = len(data)
        while i < n:
            best = None
            for x in range(256):           # x = 거리·길이 묶음
                if x + 256 not in C: continue
                dist = (x >> 3) + 1; ln = (x & 7) + 2
                if i + ln > n: continue
                r = (s.w - dist) & 63; ok = True; tmp = bytearray(s.ring); ww = s.w; rr = r
                for k in range(ln):
                    c = tmp[rr]
                    if c != data[i + k]: ok = False; break
                    tmp[ww] = c; ww = (ww + 1) & 63; rr = (rr + 1) & 63
                if ok:
                    lit = sum(C[b][0] for b in data[i:i + ln])
                    gain = lit - C[x + 256][0]
                    if gain > 0 and (best is None or gain > best[0]): best = (gain, x, ln)
            if best:
                _, x, ln = best; s.put(C[x + 256])
                for k in range(ln):
                    s.ring[s.w] = data[i + k]; s.w = (s.w + 1) & 63
                i += ln
            else:
                b = data[i]; s.put(C[b]); s.ring[s.w] = b; s.w = (s.w + 1) & 63; i += 1
    def bytes(s):
        b = s.bits + bytearray(-len(s.bits) % 32)
        return b''.join(struct.pack('<I', int(''.join(map(str, b[i:i+32])), 2)) for i in range(0, len(b), 32))
def pack(dds):
    assert dds[:4] == b'DDS ' and len(dds) == 0x80 + dds_size(dds[:0x80])
    e = Enc(); e.write(CH, dds[:0x80]); e.w = 0      # 게임은 머리 뒤 창 위치 0(0x80B 라 같음)
    e.write(CF[kind(dds[84:88])], dds[0x80:])
    return e.bytes()

# 최적 분할(창 = 항상 직전 64바이트 출력이므로 경로와 무관) — pack 을 이것으로 바꿈
import numpy as np
def _seg_bits(C, hist, data):
    """hist(앞 출력) 뒤에 data 를 C 로 부호화한 기호 열"""
    full = np.frombuffer(bytes(hist[-64:]) + bytes(data), np.uint8); h = len(full) - len(data); n = len(data)
    lit = np.array([C[b][0] for b in range(256)], np.int64)[full[h:]]
    INF = 1 << 40
    bestc = np.full((10, n), INF, np.int64); bestx = np.zeros((10, n), np.int32)
    for d in range(1, 33):   # 기호 256~511 = 거리 1~32 × 길이 2~9
        eq = np.zeros(n, bool)
        src = np.arange(h, h + n) - d
        ok = src >= 0
        eq[ok] = full[src[ok]] == full[h:][ok]
        # 겹침 복사도 같은 비교(출력 = 입력) · 연속 길이(최대 9)
        e = np.concatenate([eq, np.zeros(9, bool)])
        cnt = np.zeros(n, np.int32); alive = np.ones(n, bool)
        for k in range(9):
            alive &= e[k:k + n]; cnt += alive
        for L in range(2, 10):
            x = ((d - 1) << 3) | (L - 2); c = C[x + 256][0]
            m = (cnt >= L) & (c < bestc[L])
            bestc[L][m] = c; bestx[L][m] = x
    cost = [0] * (n + 1); ch = [0] * n
    bc = bestc.tolist(); bx = bestx.tolist(); lt = lit.tolist()
    for i in range(n - 1, -1, -1):
        b = lt[i] + cost[i + 1]; how = -1
        for L in range(2, 10):
            if i + L <= n:
                v = bc[L][i] + cost[i + L]
                if v < b: b = v; how = L
        cost[i] = b; ch[i] = how
    out = []; i = 0
    while i < n:
        L = ch[i]
        if L < 0: out.append(C[data[i]]); i += 1
        else: out.append(C[bx[L][i] + 256]); i += L
    return out
def pack(dds):
    assert dds[:4] == b'DDS ' and len(dds) == 0x80 + dds_size(dds[:0x80])
    syms = _seg_bits(CH, b'', dds[:0x80]) + _seg_bits(CF[kind(dds[84:88])], dds[:0x80], dds[0x80:])
    bits = []
    for l, v in syms: bits.extend((v >> k) & 1 for k in range(l - 1, -1, -1))
    bits += [0] * (-len(bits) % 32)
    a = np.array(bits, np.uint8).reshape(-1, 32)
    w = (a.astype(np.uint64) << np.arange(31, -1, -1, dtype=np.uint64)).sum(1).astype('<u4')
    return w.tobytes()
