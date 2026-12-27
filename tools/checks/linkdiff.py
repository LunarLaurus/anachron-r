#!/usr/bin/env python3
"""Sorts the differences of linker jobs into those in bytes the linker never sets and the rest.
usage: tools/recompile.py verify <linker> INSTALL jobs/ --keep DIR
       python3 -I tools/checks/linkdiff.py DIR [SPEC INSTALL JOBS [TARGET]]
Handles .EXE, .PDB and .ILK files; console differences are reported by verify itself. Exits 1 if anything is unexplained.

A heap address is accepted only where the original alone shows one: a word that changes when the original's heap moves.
With SPEC INSTALL JOBS the original is run again for every job whose .PDB or .ILK differs, its heap moved by a longer
environment, into DIR/heap (relink.py fills that folder itself). Without those runs no word counts as an address."""
import sys, os, struct, collections, shutil, subprocess, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT + '/tools', ROOT + '/recomp']
import recompile as r
def word(x,i): return struct.unpack_from('<I',x,i)[0] if 0<=i<=len(x)-4 else 0

def mask(data): return r.mask_link_temp(r.mask_clock(r.mask_pdb_id(data)))
def read(path):
    with open(path,'rb') as f: return mask(f.read())
def differing(a, b): return {i&~3 for i in range(len(a)) if a[i]!=b[i]}

# the lengths of an extra environment variable: none, twice over as the control, and three that move the heap
HEAP_RUNS = (('0', 0), ('0b', 0), ('100', 100), ('3000', 3000), ('20000', 20000))

def heap_runs(keep, env, d, names, link):
    """link(name, env) runs the original for one job in the folder d. Its .PDB and .ILK go to keep/heap/RUN/name. LINK
    puts its temporary name, of one to four digits, into an .ILK, so the same job can give files of other sizes than
    keep/original holds, where no word lines up: such a run is made again, at most 8 times in all."""
    for label, pad in HEAP_RUNS:
        for name in names:
            want={f.upper(): os.path.getsize(f'{keep}/original/{name}/{f}') for f in os.listdir(f'{keep}/original/{name}')}
            got={}
            for _ in range(8):
                try: link(name, dict(env, ANACHRON_HEAP_PAD='x'*pad) if pad else env)
                except subprocess.TimeoutExpired: break                     # no evidence for this job
                got={f.upper(): data for f, data in r.snapshot(d).items() if f.upper().endswith(('.PDB','.ILK'))}
                if all(len(data)==want.get(f, len(data)) for f, data in got.items()): break
            else: got={}                                                    # never those sizes
            out=f'{keep}/heap/{label}/{name}'; os.makedirs(out, exist_ok=True)
            for f, data in got.items():
                with open(f'{out}/{f}','wb') as o: o.write(data)

def moved_words(keep, job, name, size):
    """the words of this file that follow where the original's heap lies: they change in a run with the heap moved and not
    between the two runs with it in the same place. Empty when a run is missing or gave a file of another size."""
    def run(label):
        try: x=read(f'{keep}/heap/{label}/{job}/{name.upper()}')
        except OSError: return None
        return x if len(x)==size else None
    base, same = run('0'), run('0b')
    if base is None or same is None: return set()
    moved=set()
    for label, pad in HEAP_RUNS:
        other = run(label) if pad else None
        if other is not None: moved |= differing(base, other)
    return moved - differing(base, same)

def unexplained(a, b, words, ilk, moved=frozenset()):
    """the differing words of a .PDB or .ILK that are none of the things the original leaves unset (docs/quirks.md).
    moved: the words shown to be addresses (moved_words)"""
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
    # LINK 8.00's .ILK keeps the address of its mapping at 0x2c. Behind it: the times of the files it wrote (FILETIME, at
    # 0x30 and in a DLL at 0x308), the PDB's random id, and in each function's record (tag 0a 00 0d 00) the same unset
    # stack buffer 7.10 has: 28 bytes, in the original with the string descriptor (longest length 0x147) Wine left there
    eight=ilk and word(a,0x2c)==word(b,0x2c)==0x57ff0000
    def filetime(x,i): return word(x,i)|word(x,i+4)<<32
    def time_at(i):                 # one of those times: both of this century's end, and less than a step of the high word apart
        return (eight and (i in (0x30,0x308) or (a[i:i+8]==a[0x308:0x310] and b[i:i+8]==b[0x308:0x310]))   # a DLL repeats the second
                and word(a,i+4)>>16==word(b,i+4)>>16==0x1dd and abs(filetime(a,i)-filetime(b,i))<1<<32)
    def time8(i): return time_at(i) or time_at(i-4)                             # the low word, or the high one
    def id8(i): return eight and 0x320<=i<0x330
    def buffer8(i): return eight and any(a[m:m+4]==b[m:m+4]==b'\x0a\0\x0d\0' and a[m+10:m+12]==b'\x47\x01' for m in range(i-28,i,4) if m>=0)
    before=[i for i in words if stale(i)][:2]                      # no file has had more than two
    left=[i for i in words if not (i in moved and wine(word(a,i)) and heap(word(b,i)) or i in before or stack(i) or padding(i) or name_end(i) or half(i) or exe_time(i) or pdb_id(i) or buffer(i) or itanium(i) or between(i) or last_name(i) or objname(i) or time8(i) or id8(i) or buffer8(i))]
    # ... and the alignment gap before a text: the same old pointer in every gap of the file
    return [] if late and all(stale(i) for i in left) and len({word(a,i) for i in left})==1 else left

def misc_reserved(data):
    """the three bytes after the Unicode flag of the MISC debug record, which nothing sets: the record the debug directory
    of a PE32 program points at"""
    num=lambda at, n=4: int.from_bytes(data[at:at+n],'little')
    if data[:2]!=b'MZ' or data[num(60):num(60)+4]!=b'PE\0\0': return set()
    h=num(60); opt=h+24; table=opt+num(h+20,2); out=set()
    rva, size = num(opt+96+8*6), num(opt+100+8*6)                          # data directory 6
    for k in range(num(h+6,2)):
        va, length, raw = (num(table+40*k+at) for at in (12,16,20))
        if rva and va<=rva<va+length:
            for entry in range(raw+rva-va, min(raw+rva-va+size, len(data)-27), 28):
                record=num(entry+24)
                if num(entry+12)==4 and data[record:record+8]==struct.pack('<II',1,0x110): out|={record+9,record+10,record+11}
    return out

def original_runs(root, spec, install, jobs, target='linux-x64'):
    """fill root/heap for the jobs whose .PDB or .ILK differs"""
    names=[j for j in sorted(os.listdir(root+'/original')) if os.path.isdir(f'{root}/original/{j}')
           and any(f.endswith(('.PDB','.ILK')) for f in os.listdir(f'{root}/original/{j}'))]
    shutil.rmtree(root+'/heap', ignore_errors=True)
    if not names: return
    t=r.Tool(spec, target); install=t.install(os.path.abspath(install))
    paths={os.path.basename(j): j for j in r.jobs_in(os.path.abspath(jobs))}
    with tempfile.TemporaryDirectory() as tmp:
        env, d = r.wine_prefix(t, install, tmp)
        def link(name, env):
            shutil.rmtree(d); r.copy_job(paths[name], d)
            r.run_wine(t, env, d, r.args_of(paths[name]))
        heap_runs(root, env, d, [n for n in names if n in paths], link)
        shutil.rmtree(tmp+'/prefix', ignore_errors=True)

def main(root, *original):
    root=os.path.abspath(root)
    if original: original_runs(root, *original)
    bad=collections.Counter(); other=[]; explained=[]
    for job in sorted(j for j in os.listdir(root+'/original') if os.path.isdir(f'{root}/original/{j}')):
        for f in os.listdir(f'{root}/original/{job}'):
            g=[x for x in os.listdir(f'{root}/native/{job}') if x.upper()==f.upper()]
            if not g: other.append((job,f,'missing')); continue
            a,b=read(f'{root}/original/{job}/{f}'), read(f'{root}/native/{job}/{g[0]}')
            if len(a)!=len(b): other.append((job,f,'size')); continue
            d=[i for i in range(len(a)) if a[i]!=b[i]]
            if not d: continue
            if f.endswith(('.PDB','.ILK')):
                words={i&~3 for i in d}
                n=len(unexplained(a,b,words,f.endswith('.ILK'),moved_words(root,job,f,len(a))))
                if n: other.append((job,f,f'{n} non-address words'))
                else: bad[f[-3:]+' heap addresses only']+=1; explained.append((job,f))
            else:
                if f.endswith('.EXE') and set(d)<=misc_reserved(a): bad['EXE reserved padding only']+=1; explained.append((job,f))
                else: other.append((job,f,f'{len(d)} bytes'))
    print(dict(bad)); print('unexplained:',len(other),other[:8])
    names=lambda pairs: {job: sorted(f for j,f in pairs if j==job) for job in sorted({j for j,_ in pairs})}
    wrong={job for job,_,_ in other}; clean=names([(j,f) for j,f in explained if j not in wrong])
    print('links that differ only in unset bytes:',len(clean),clean)
    print('links with a difference left unexplained:',len(wrong),names([(j,f) for j,f,_ in other]))
    return 1 if other else 0

if __name__ == '__main__': sys.exit(main(*sys.argv[1:]))
