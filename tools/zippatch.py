# -*- coding: utf-8 -*-
r"""원본 zip 을 «항목 순서·머리 형식 그대로» 다시 쓰기(2026-12-17)
바뀌지 않은 항목 = 지역 머리+데이터 원본 바이트 복사, 바뀐 항목 = 같은 압축 방식으로 새로(CRC·크기), 새 항목 = 끝에 추가(저장).
중앙 목차는 원본 레코드(extra·시각 포함)에서 위치·CRC·크기만 고침. pad = 주석 길이(하드 복사본 크기 판정용)."""
import struct, zlib, zipfile
def rebuild(src, repl, add=None, pad=0):
    """repl/add: {이름(원본 대소문자 무시): 바이트}. 반환 = 새 zip 바이트"""
    raw = open(src, 'rb').read(); z = zipfile.ZipFile(src)
    low = {k.lower(): v for k, v in repl.items()}; used = set()
    eocd = raw.rfind(b'PK\x05\x06'); cd_size, cd_off = struct.unpack_from('<II', raw, eocd + 12)
    cds = []; p = cd_off
    for i in z.infolist():
        assert raw[p:p + 4] == b'PK\x01\x02'
        nl, el, cl = struct.unpack_from('<HHH', raw, p + 28); cds.append(bytearray(raw[p:p + 46 + nl + el + cl])); p += 46 + nl + el + cl
    out = bytearray(); newcd = []
    for i, cd in zip(z.infolist(), cds):
        lo = i.header_offset; nl, el = struct.unpack_from('<HH', raw, lo + 26)
        key = i.filename.lower()
        if key in low:
            data = low[key]; used.add(key); crc = zlib.crc32(data) & 0xffffffff
            if i.compress_type == 8:
                c = zlib.compressobj(9, zlib.DEFLATED, -15); comp = c.compress(data) + c.flush()
            else:
                assert i.compress_type == 0; comp = data
            lh = bytearray(raw[lo:lo + 30 + nl + el]); struct.pack_into('<III', lh, 14, crc, len(comp), len(data))
            struct.pack_into('<III', cd, 16, crc, len(comp), len(data))
            body = bytes(lh) + comp
        else:
            body = raw[lo:lo + 30 + nl + el + i.compress_size]
        struct.pack_into('<I', cd, 42, len(out)); out += body; newcd.append(bytes(cd))
    assert used == set(low), ('없는 항목', set(low) - used)
    for name, data in (add or {}).items():
        nm = name.encode('ascii'); crc = zlib.crc32(data) & 0xffffffff
        t = cds[0]; dt = bytes(t[12:16])
        lh = struct.pack('<IHHH', 0x04034b50, 10, 0, 0) + dt + struct.pack('<IIIHH', crc, len(data), len(data), len(nm), 0) + nm
        cd = bytearray(struct.pack('<IHHHH', 0x02014b50, 40, 10, 0, 0) + dt + struct.pack('<IIIHHHHHII', crc, len(data), len(data), len(nm), 0, 0, 0, 0, 0x20, len(out)) + nm)
        out += lh + data; newcd.append(bytes(cd))
    cdo = len(out); cdb = b''.join(newcd); out += cdb
    out += struct.pack('<IHHHHIIH', 0x06054b50, 0, 0, len(newcd), len(newcd), len(cdb), cdo, pad) + b'\0' * pad
    return bytes(out)
if __name__ == '__main__':
    import sys
    b = rebuild(sys.argv[1], {})
    print('무변경 재작성 = 원본', b == open(sys.argv[1], 'rb').read())
