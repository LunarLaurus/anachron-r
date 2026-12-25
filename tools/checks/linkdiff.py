#!/usr/bin/env python3
"""Sorts the differences of linker jobs into those in bytes the linker never sets and the rest.
usage: tools/recompile.py verify <linker> INSTALL jobs/ --keep DIR ; python3 -I tools/checks/linkdiff.py DIR
Handles .EXE and .PDB files; console differences are reported by verify itself."""
import sys, os, struct, collections
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT + '/tools', ROOT + '/recomp']
import recompile as r
def word(x,i): return struct.unpack_from('<I',x,i)[0] if 0<=i<=len(x)-4 else 0

def unexplained(a, b, words, ilk):
    """the differing words of a .PDB or .ILK that are none of the things the original leaves unset (docs/quirks.md)"""
    def heap(x): return 0x10000<x<0x80000000
    # a stack address at any alignment: Wine's main stack on one side, the host's on the other (below 2 GB, or 256 MB in a
    # 32-bit build)
    def stack(i): return ilk and any(0x500000<=word(a,j)<0x600000 and word(b,j)>>20 in (0x7ef, 0x0ef) for j in range(i-3,i+4))
    # a pointer left over before a string in the .ILK; the host's memory there is zero
    def stale(i): return ilk and heap(word(a,i)) and word(b,i)==0 and a[i+4:i+5].isascii() and (a[i+4:i+5].isalpha() or a[i+4:i+5] in (b'?',b'_'))
    # padding beside the two 16-bit fields of a section contribution (section, offset, size, flags, module) in a .PDB
    def flags(i): return word(a,i)>>29 != 0 and word(a,i)&0xe0 != 0 and word(a,i)==word(b,i)
    def padding(i): return not ilk and word(a,i)&0xffff==word(b,i)&0xffff and word(b,i)>>16==0 and (flags(i+12) or flags(i-4))
    before=[i for i in words if stale(i)][:2]                      # no file has had more than two
    return [i for i in words if not (heap(word(a,i)) and heap(word(b,i)) or i in before or stack(i) or padding(i))]

root=sys.argv[1]; bad=collections.Counter(); other=[]
for job in sorted(j for j in os.listdir(root+'/original') if os.path.isdir(f'{root}/original/{j}')):
    for f in os.listdir(f'{root}/original/{job}'):
        g=[x for x in os.listdir(f'{root}/native/{job}') if x.upper()==f]
        if not g: other.append((job,f,'missing')); continue
        a=r.mask_clock(open(f'{root}/original/{job}/{f}','rb').read()); b=r.mask_clock(open(f'{root}/native/{job}/{g[0]}','rb').read())
        if len(a)!=len(b): other.append((job,f,'size')); continue
        d=[i for i in range(len(a)) if a[i]!=b[i]]
        if not d: continue
        if f.endswith(('.PDB','.ILK')):
            words={i&~3 for i in d}
            n=len(unexplained(a,b,words,f.endswith('.ILK')))
            if n: other.append((job,f,f'{n} non-address words'))
            else: bad[f[-3:]+' heap addresses only']+=1
        else:
            misc=a.find(struct.pack('<II',1,0x110))
            if f.endswith('.EXE') and misc>0 and all(misc+9<=i<misc+12 for i in d): bad['EXE reserved padding only']+=1
            else: other.append((job,f,f'{len(d)} bytes'))
print(dict(bad)); print('unexplained:',len(other),other[:8])
