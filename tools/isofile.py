# -*- coding: utf-8 -*-
"""XISO 안 파일 하나 꺼내기(읽기 전용). python tools/isofile.py <iso> <경로> <출력>"""
import sys
sys.path.insert(0, r'C:/claude/project/segagtonline-kr-patch/tools')
from xdvdfs import walk
def get(iso, path):
    with open(iso,'rb') as f:
        for p,s,z in walk(f):
            if p.lower().lstrip('/')==path.lower().lstrip('/'):
                f.seek(s*2048); return f.read(z)
    raise KeyError(path)
if __name__=='__main__':
    open(sys.argv[3],'wb').write(get(sys.argv[1],sys.argv[2]))
