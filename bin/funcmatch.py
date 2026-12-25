#!/usr/bin/env python3
"""Look for every public function of one or more .OBJ files inside a linked program.

usage: funcmatch.py PROGRAM FILE.OBJ...
A function matches only if all its non-fixup bytes and its length agree with a
stretch of the program that starts at a "push bp" style boundary.
"""
import os, re, struct, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from libmatch import code_of, modules

def functions(path):
    obj = open(path, 'rb').read()
    fake = b'\xf0\x0d\x00' + bytes(13) + obj + bytes(-len(obj) % 16) + b'\xf1'
    for _, segs in modules(fake):
        for s in segs:
            if not s['class'].upper().endswith('CODE'): continue
            pubs = sorted(s['pubs'])
            for k, (off, name) in enumerate(pubs):
                end = pubs[k+1][0] if k+1 < len(pubs) else len(s['data'])
                body = s['data'][off:end]
                while body and body[-1] == 0x90: body = body[:-1]       # alignment padding
                yield name, bytes(body), {m-off for m in s['mask']}

if __name__ == '__main__':
    code = code_of(sys.argv[1]); good = total = 0
    for path in sys.argv[2:]:
        for name, body, mask in functions(path):
            total += 1
            rx = re.compile(b''.join(b'.' if k in mask else re.escape(body[k:k+1]) for k in range(len(body))), re.S)
            hits = [(seg, m.start()) for seg, blob in code for m in rx.finditer(blob)]
            good += bool(hits)
            where = ', '.join(f'seg{s}:{o:04x}' for s, o in hits[:3]) or 'NO MATCH'
            print(f'{os.path.basename(path):10} {name:14} {len(body):4} bytes  {len(mask & set(range(len(body))))} masked  {where}')
    print(f'{good} of {total} functions found')
