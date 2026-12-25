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
    def wine(x): return 0x100000<x<0x80000000                       # its heap and stack are above this; small numbers are data
    # a stack address at any alignment: Wine's main stack on one side, the host's on the other (below 2 GB, or 256 MB in a
    # 32-bit build)
    def stack(i): return ilk and any(0x500000<=word(a,j)<0x600000 and word(b,j)>>20 in (0x7ef, 0x0ef) for j in range(i-3,i+4))
    # a pointer left over before a string in the .ILK; the host's memory there is zero
    def stale(i): return ilk and heap(word(a,i)) and word(b,i)==0 and a[i+4:i+5].isascii() and (a[i+4:i+5].isalpha() or a[i+4:i+5] in (b'?',b'_'))
    # padding beside the two 16-bit fields of a section contribution (section, offset, size, flags, module) in a .PDB
    def flags(i): return word(a,i)>>29 != 0 and word(a,i)&0xe0 != 0 and word(a,i)==word(b,i)
    def padding(i): return not ilk and word(a,i)&0xffff==word(b,i)&0xffff and word(b,i)>>16==0 and (flags(i+12) or flags(i-4))
    # LINK 7.10: up to three bytes between a symbol's name and the next record, in a PDB of the 7.00 format
    seven=a.startswith(b'Microsoft C/C++ MSF 7.00')
    def name_end(i):
        k=next((k for k in range(i,i+4) if a[k:k+1]==b'\0'),None)
        return seven and (k is not None and a[i:k+1]==b[i:k+1]) and a[i+7:i+8] in (b'\x10',b'\x11') and a[i+4:i+8]==b[i+4:i+8]
    # LINK 7.10's .ILK: the page of a view placed from the top of the address space, in a halfword, and the time of the .exe
    late=ilk and word(a,0x2c)>>16==word(b,0x2c)>>16==0x1dd
    def half(i): return late and any(a[k:k+2]!=b[k:k+2] and 0x3f00<=word(a,k)&0xffff<0x8000 and word(b,k)&0xff00 in (0x7e00,0x1e00) and a[k+2:k+4]==b[k+2:k+4] and (word(a,i)^word(b,i))&(0xffff<<(16*(k-i)//2) ^ 0xffffffff)==0 for k in (i,i+2))
    def exe_time(i): return late and i in (0x28,0x2c)
    # ... the PDB's random id in its header, and 32 bytes of a stack buffer in each function's record: the original has the
    # string descriptor (longest length 0x148) that Wine left there, the host the path LINK itself had put there before
    def pdb_id(i): return late and 0x320<=i<0x330
    def buffer(i): return late and any(word(a,k)&0xffff==word(b,k)&0xffff==0x0d and word(a,k+8)>>16==0x148 and heap(word(a,k+36)) and heap(word(b,k+36)) for k in range(i-32,i-3,4))
    # ... and, in a library's first function, the section number LINK sets for Itanium programs only
    def itanium(i): return late and word(a,i)&0xffff==word(b,i)&0xffff==0x0d and word(a,i+8)>>16==0x148 and heap(word(a,i+36))
    # ... and the two bytes between fields of the same record that nothing sets
    def between(i): return late and a[i:i+1]+a[i+2:i+4]==b[i:i+1]+b[i+2:i+4] and any(word(a,k)&0xffff==0x0d and word(a,k+8)>>16==0x148 and heap(word(a,k+36)) for k in (i+12,i+16))
    # ... and the last name of a module, which no record follows: only the top byte of a stack address
    def last_name(i): return seven and a[i:i+3]==b[i:i+3] and a[i+2]==0 and a[i+3]<2 and b[i+3] in (0x7e,0x1e)
    # ... and the four bytes that fill an S_OBJNAME record whose name ends on a word
    def objname(i): return seven and a[i-5:i]==b[i-5:i]==b'.obj\0' and word(b,i)==0 and word(a,i)<0x100
    before=[i for i in words if stale(i)][:2]                      # no file has had more than two
    left=[i for i in words if not (wine(word(a,i)) and heap(word(b,i)) or i in before or stack(i) or padding(i) or name_end(i) or half(i) or exe_time(i) or pdb_id(i) or buffer(i) or itanium(i) or between(i) or last_name(i) or objname(i))]
    # ... and the alignment gap before a text: the same old pointer in every gap of the file
    return [] if late and all(stale(i) for i in left) and len({word(a,i) for i in left})==1 else left

root=sys.argv[1]; bad=collections.Counter(); other=[]
for job in sorted(j for j in os.listdir(root+'/original') if os.path.isdir(f'{root}/original/{j}')):
    for f in os.listdir(f'{root}/original/{job}'):
        g=[x for x in os.listdir(f'{root}/native/{job}') if x.upper()==f]
        if not g: other.append((job,f,'missing')); continue
        a,b=(r.mask_link_temp(r.mask_clock(r.mask_pdb_id(open(x,'rb').read()))) for x in (f'{root}/original/{job}/{f}',f'{root}/native/{job}/{g[0]}'))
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
