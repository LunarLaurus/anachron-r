#!/usr/bin/env python3
"""Jobs for Turbo Assembler: seeded sources in MASM and Ideal mode with varied command lines.
    asm_jobs.py OUT [--count N] [--seed S] [--flat]
Every fourth program has a mistake in it on purpose, so that the error reports are compared too.
--flat writes 32-bit flat-model programs, for TASM32."""
import argparse, os, random, re

a = argparse.ArgumentParser()
a.add_argument('out'); a.add_argument('--count', type=int, default=40); a.add_argument('--seed', type=int, default=1); a.add_argument('--flat', action='store_true')
o = a.parse_args()

R16 = ['ax', 'bx', 'cx', 'dx', 'si', 'di', 'bp']
R8 = ['al', 'ah', 'bl', 'bh', 'cl', 'ch', 'dl', 'dh']
R32 = ['eax', 'ebx', 'ecx', 'edx', 'esi', 'edi']
CC = ['z', 'nz', 'c', 'nc', 'a', 'be', 'g', 'le', 's', 'o', 'p']

def number(rng, bits=16):
    v = rng.choice([0, 1, 2, 127, 128, 255, rng.randrange(1 << bits)]) & ((1 << bits) - 1)
    return rng.choice([str(v), '0%xh' % v, '%sb' % bin(v)[2:], '%so' % oct(v)[2:]])

def real(rng):
    return rng.choice(['1.0', '-2.5', '0.1', '3.14159265358979', '1.0E10', '-7.25E-5', '123456.789', '1.0E38', '0.3333333333333333333'])

def instruction(rng, cpu, data, labels, ideal):
    w, b = rng.choice(R16), rng.choice(R8)
    v = data[0]
    address = rng.choice([(v, ''), (v, 'bx'), (v, f'si+{rng.randrange(300)}'), ('', 'bp+di-4'), ('', 'es:di'), ('', f'bx+si+{number(rng, 7)}')])
    def mem(size):
        """the same operand as each mode spells it"""
        name, index = address
        seg, index = ('es:', index[3:]) if index.startswith('es:') else ('', index)
        if ideal: return f'[{size} {seg}{"+".join(x for x in (name, index) if x)}]'
        return f'{size} ptr {seg}{name}[{index}]' if index else f'{size} ptr {seg}{name}'
    pool = [f'mov {w},{number(rng)}', f'mov {b},{number(rng, 8)}', f'add {w},{rng.choice(R16)}', f'sub {b},{rng.choice(R8)}',
            f'mov {w},{mem("word")}', f'mov {mem("byte")},{number(rng, 8)}', f'cmp {w},{number(rng)}', f'and {w},{number(rng)}',
            f'xor {w},{w}', f'push {w}', f'pop {w}', f'inc {b}', f'dec {mem("word")}', f'shl {w},1', f'ror {b},cl', f'mul {b}', f'div {w}',
            f'lea {w},{mem("word")}', 'rep movsb', 'cld', 'repne scasw', 'int 21h', 'xchg ax,bx', 'cbw', 'cwd', 'lahf',
            f'mov {w},offset {data[0]}', f'mov {w},seg {data[0]}', f'mov {w},size {data[1]} + length {data[1]}',
            f'mov {w},({number(rng, 8)} shl 4) or {number(rng, 4)}', f'mov {w},high {number(rng)} + low {number(rng)}']
    if labels: pool += [f'j{rng.choice(CC)} {rng.choice(labels)}', f'jmp {rng.choice(labels)}', f'call {rng.choice(labels)}']
    if cpu >= 286: pool += [f'push {number(rng)}', 'pusha', 'popa', f'imul {w},{w},{rng.randrange(100)}', f'shl {w},{rng.randrange(2, 15)}', 'enter 8,0', 'leave']
    if cpu >= 386:
        e = rng.choice(R32)
        pool += [f'mov {e},{number(rng, 32)}', f'movzx {e},{b}', f'movsx {w},{b}', f'mov {e},[eax+ecx*4+{number(rng, 8)}]', f'bt {e},{rng.randrange(31)}',
                 f'shld {e},edx,{rng.randrange(1, 31)}', f'set{rng.choice(CC)} {b}', f'bsf {e},ecx', f'push {e}', 'cdq', f'imul {e},{e}']
    if cpu >= 486: pool += [f'bswap {rng.choice(R32)}', 'xadd ax,bx', 'cmpxchg cx,dx']
    return rng.choice(pool)

def data_items(rng, ideal):
    out, names = [], ['v0', 'tab']
    out.append(f'v0 dw {number(rng)}')
    out.append(f'tab db {rng.randint(2, 40)} dup ({number(rng, 8)})')
    for k in range(rng.randint(1, 9)):
        n = f'd{k}'
        out.append(rng.choice([
            f'{n} db "text {k}",13,10,0', f"{n} db 'a''b',0", f'{n} dw {number(rng)},{number(rng)},?', f'{n} dd {number(rng, 32)}',
            f'{n} dd {real(rng)}', f'{n} dq {real(rng)}', f'{n} dt {real(rng)}', f'{n} dq {number(rng, 32)}', f'{n} dt {rng.randrange(10**17)}',
            f'{n} dw 3 dup (2 dup (1,2),{number(rng)})', f'{n} dd {n}', f'{n} dw offset v0,offset tab+{rng.randrange(9)}', f'{n} dw $-tab',
            f'{n} db {rng.randint(1, 300)} dup (?)']))
    return out

def program(rng, n, broken):
    ideal = rng.random() < 0.3
    cpu = rng.choice([86, 86, 286, 386, 386, 486])      # 86 is the 8086: the numbers are compared
    fpu = rng.random() < 0.3
    model = rng.choice(['tiny', 'small', 'small', 'medium', 'compact', 'large', None])
    L = []
    if rng.random() < 0.5: L.append(f'title job {n}')
    if rng.random() < 0.3: L.append('page 40,100')
    if ideal: L.append('ideal')
    cpu_line = {86: '', 286: 'p286' if ideal else '.286', 386: 'p386' if ideal else '.386', 486: 'p486' if ideal else '.486'}[cpu]
    if cpu == 86 and ideal: cpu_line = 'p8086'
    if model:
        L += [f'model {model}' if ideal else f'.model {model}', cpu_line]
    else:
        L.append(cpu_line)
    if fpu: L.append(('p387' if ideal else '.387') if cpu >= 386 else ('p8087' if ideal else '.8087'))
    if ideal: L.append('locals')
    elif rng.random() < 0.5: L.append('locals @@')
    L += [f'K equ {number(rng, 8)}', f'S = {number(rng, 8)}', 'S = S + K', 'include "inc.asm"' if ideal else 'include inc.asm']
    if ideal:
        L += ['struc pt', ' x dw ?', ' y dw 7', ' z db "q"', 'ends pt']
    else:
        L += ['pt struc', ' x dw ?', ' y dw 7', ' z db "q"', 'pt ends']
    items = data_items(rng, ideal)
    seg_code, seg_data = [], []
    if model:
        seg_data = ['dataseg' if ideal else '.data']
        codeseg = ['codeseg' if ideal else '.code']
    else:
        if ideal:
            seg_data, codeseg = ["segment data word public 'DATA'"], ['ends', "segment code para public 'CODE'", 'assume cs:code,ds:data']
        else:
            seg_data, codeseg = ["data segment word public 'DATA'"], ['data ends', "code segment para public 'CODE'", 'assume cs:code,ds:data']
    L += seg_data + items
    L.append(f's1 pt <1,{number(rng)}>' if not ideal else f's1 pt <1,{number(rng)}>')
    L.append('s2 pt 3 dup (<,,"z">)')
    if rng.random() < 0.4: L += ['public v0', 'public start']
    if rng.random() < 0.4: L.append('global ext_word:word' if ideal else 'extrn ext_word:word')
    if rng.random() < 0.3: L.append('even')
    L += codeseg
    labels = [f'l{k}' for k in range(rng.randint(2, 7))]
    if rng.random() < 0.8: L.append('jumps')       # without it a long conditional jump is an error
    L.append('start:')
    if rng.random() < 0.6: L.append(' jmp done              ; forward')
    if rng.random() < 0.4: L.append(' mov ax,later          ; forward constant')
    if rng.random() < 0.4: L.append(' mov al,[byte cs:fwdbyte]     ; forward data' if ideal else ' mov al,byte ptr cs:fwdbyte   ; forward data')
    for lab in labels:
        L.append(f'{lab}:')
        for _ in range(rng.randint(2, 14)):
            r = rng.random()
            if r < 0.07: L.append(f' mac {rng.choice(R16)},{number(rng)}')
            elif r < 0.11:
                L += [f' rept {rng.randint(1, 5)}', f'  {instruction(rng, cpu, ["v0", "tab"], [], ideal)}', ' endm']
            elif r < 0.14:
                L += [' irp reg,<ax,bx,cx>', '  push reg', ' endm']
            elif r < 0.19:
                L += [f' if K gt {rng.randrange(256)}', f'  {instruction(rng, cpu, ["v0", "tab"], [], ideal)}', ' else', '  nop', ' endif']
            elif r < 0.22: L.append(f' mov {rng.choice(R16)},[s1.y]' if ideal else f' mov {rng.choice(R16)},s1.y')
            elif r < 0.26 and fpu:
                L.append(' ' + rng.choice(['finit', 'fld1', 'fldz', 'fldpi', 'faddp st(1),st', 'fwait', 'fsqrt', 'fxch',
                                     *(['fmul [dword v0]', 'fstp [qword tab]', 'fild [word v0]'] if ideal else ['fmul dword ptr v0', 'fstp qword ptr tab', 'fild word ptr v0'])]))
            else: L.append(' ' + instruction(rng, cpu, ['v0', 'tab'], labels, ideal))
    if rng.random() < 0.5:
        L += ['@@wait:', ' dec cx', ' jnz @@wait']
    L += ['done:', ' mov ax,4C00h', ' int 21h', 'later equ 1234h']
    if ideal:
        L += ['proc worker near', ' arg first:word, second:word', ' local tmp:word', ' push bp', ' mov bp,sp', ' sub sp,2', ' mov ax,[first]', ' add ax,[second]',
              ' mov [tmp],ax', ' mov sp,bp', ' pop bp', ' ret', 'endp worker']
    else:
        L += ['worker proc near', ' arg first:word, second:word', ' local tmp:word', ' push bp', ' mov bp,sp', ' sub sp,2', ' mov ax,first', ' add ax,second',
              ' mov tmp,ax', ' mov sp,bp', ' pop bp', ' ret', 'worker endp']
    L.append('fwdbyte db 5')
    if not model: L.append('ends' if ideal else 'code ends')
    if broken:
        bad = rng.choice([' mov ax,bl', ' jmp nowhere', ' frob ax', ' mov [bx],1', ' push al', ' db 300', 'start: nop', ' .err', ' if', ' mov eax,es:[zz]'])
        L.insert(L.index('done:'), bad)
    L.append('end start')
    return ideal, L

INCLUDE = ['mac macro r,v', ' local skip', ' cmp r,v', ' je skip', ' mov r,v', 'skip:', ' endm']
OPTIONS = ['', '/ml', '/mx', '/zi', '/zd', '/m2', '/l', '/la', '/c /l', '/zi /m3 /la', '/n /l', '/t', '/a', '/s', '/jJUMPS /m2', '/dEXTRA=3 /l', '/e', '/r /w2', '/x /l', '/q']

R32ALL = R32 + ['ebp']
OPTIONS32 = ['/ml', '', '/mx /zi', '/mu /zd', '/ml /m2', '/ml /l', '/la', '/c /l', '/ml /zi /m3 /la', '/n /l', '/t', '/a /ml', '/s', '/jJUMPS /m2',
             '/dEXTRA=3 /l', '/e', '/r /w2', '/x /l', '/q /ml', '/ml /z /os', '/ml /kh10000 /ks128', '/m /zi /l']

def flat_instruction(rng, cpu, priv, labels, ideal):
    e, f, b, w = rng.choice(R32), rng.choice(R32), rng.choice(R8), rng.choice(R16)
    index = rng.choice(['', 'ebx', f'ecx*{rng.choice([1, 2, 4, 8])}', f'ebx+esi*4+{rng.randrange(300)}', f'ebp-{4 * rng.randrange(1, 40)}'])
    def mem(size, name='v0'):
        if ideal: return f'[{size} {"+".join(x for x in (name, index) if x)}]'
        return f'{size} ptr {name}[{index}]' if index else f'{size} ptr {name}'
    pool = [f'mov {e},{number(rng, 32)}', f'add {e},{f}', f'sub {e},{number(rng, 8)}', f'mov {e},{mem("dword")}', f'mov {mem("word")},{w}',
            f'mov {mem("byte")},{number(rng, 8)}', f'lea {e},{mem("dword")}', f'cmp {e},{number(rng, 32)}', f'and {mem("dword", "tab")},{number(rng, 8)}',
            f'xor {e},{e}', f'push {e}', f'pop {e}', f'inc {mem("dword")}', f'shl {e},{rng.randrange(1, 31)}', f'ror {e},cl', f'imul {e},{f},{number(rng, 8)}',
            f'movzx {e},{b}', f'movsx {e},{w}', f'bt {e},{rng.randrange(31)}', f'shld {e},{f},{rng.randrange(1, 31)}', f'set{rng.choice(CC)} {b}',
            f'bsr {e},{f}', 'cdq', 'pushad', 'popad', 'pushfd', 'popfd', 'rep movsd', 'repe cmpsb', 'cld',
            f'mov {e},offset v0', f'mov {e},offset tab+{rng.randrange(9)}', f'mov {e},size tab + length tab', f'mov {e},({number(rng, 8)} shl 12) or {number(rng, 8)}',
            'in al,dx', f'push {number(rng, 32)}', f'test {e},{number(rng, 32)}', f'xchg {e},{f}', f'neg {mem("word")}',
            f'mov ax,fs', f'mov eax,[dword fs:0]' if ideal else 'mov eax,dword ptr fs:[0]', f'jecxz short $+2']
    if cpu >= 486: pool += [f'bswap {e}', f'xadd {e},{f}', f'cmpxchg {e},{f}', 'invlpg [dword eax]' if ideal else 'invlpg dword ptr [eax]' ] if priv else [f'bswap {e}', f'xadd {e},{f}', f'cmpxchg {e},{f}']
    if cpu >= 586: pool += ['cpuid', 'cmpxchg8b [qword tab]' if ideal else 'cmpxchg8b qword ptr tab']
    if priv: pool += ['mov eax,cr0', 'mov dr0,eax', 'cli', 'hlt', 'lgdt [pword tab]' if ideal else 'lgdt pword ptr tab']
    if labels: pool += [f'j{rng.choice(CC)} {rng.choice(labels)}', f'jmp {rng.choice(labels)}', f'call {rng.choice(labels)}', f'loop $']
    return rng.choice(pool)

def flat_program(rng, n, broken):
    ideal = rng.random() < 0.35
    lang = rng.choice(['', ', stdcall', ', C', ', pascal'])
    fpu = rng.random() < 0.35
    cpu, priv = rng.choice([386, 486, 586, 586]), rng.random() < 0.25
    def instr(labels): return flat_instruction(rng, cpu, priv, labels, ideal)
    L = []
    if rng.random() < 0.4: L.append(f'title job {n}')
    if rng.random() < 0.3: L.append('page 50,120')
    if ideal: L += ['ideal', f'p{cpu}{"" if priv else "n"}', f'model flat{lang}', 'locals']
    else: L += [f'.{cpu}{"p" if priv else ""}', f'.model flat{lang}']
    if not ideal and rng.random() < 0.5: L.append('locals @@')
    if fpu: L.append('p387' if ideal else '.387')
    L += [f'K equ {number(rng, 8)}', f'S = {number(rng, 8)}', 'S = S + K', 'include "inc.asm"' if ideal else 'include inc.asm',
          'extrn ExitProcess:near', 'extrn MessageBoxA:near', 'public start']
    if ideal: L += ['struc pt', ' x dd ?', ' y dw 7', ' z db "q"', 'ends pt', 'union both', ' dw1 dd ?', ' w1 dw ?', 'ends both', 'enum colour red, green, blue']
    else: L += ['pt struc', ' x dd ?', ' y dw 7', ' z db "q"', 'pt ends', 'both union', ' dw1 dd ?', ' w1 dw ?', 'both ends', 'colour enum red, green, blue']
    if rng.random() < 0.4: L.append(('record rec ' if ideal else 'rec record ') + 'hi:4,mid:6=3,lo:2')
    L.append('dataseg' if ideal else '.data')
    L += [re.sub(r'^(d\d+) dw (offset .*)', r'\1 dd \2', x) for x in data_items(rng, ideal)]
    L += [f's1 pt <1,{number(rng)}>', 's2 pt 3 dup (<,,"z">)', 'u1 both <>', f'clr db blue,green,{number(rng, 8)}']
    if rng.random() < 0.3: L.append(f'align {rng.choice([2, 4])}')
    if rng.random() < 0.5: L += ['udataseg' if ideal else '.data?', f'buf db {rng.randrange(1, 4000)} dup (?)']
    if rng.random() < 0.3: L += ['const' if ideal else '.const', 'msg db "constant",0']
    L.append('codeseg' if ideal else '.code')
    labels = [f'l{k}' for k in range(rng.randint(2, 8))]
    if rng.random() < 0.6: L.append('jumps')
    L.append('start:')
    if rng.random() < 0.6: L.append(' jmp done              ; forward')
    if rng.random() < 0.4: L.append(' mov eax,later         ; forward constant')
    if rng.random() < 0.6: L.append(' call worker stdcall,1,eax,offset v0')
    if rng.random() < 0.5: L.append(' call MessageBoxA stdcall,0,offset v0,0,0')
    for lab in labels:
        L.append(f'{lab}:')
        for _ in range(rng.randint(2, 20)):
            r = rng.random()
            if r < 0.07: L.append(f' mac {rng.choice(R32)},{number(rng, 32)}')
            elif r < 0.11: L += [f' rept {rng.randint(1, 6)}', f'  {instr([])}', ' endm']
            elif r < 0.14: L += [' irp reg,<eax,ebx,esi>', '  push reg', ' endm']
            elif r < 0.19: L += [f' if K gt {rng.randrange(256)}', f'  {instr([])}', ' else', '  nop', ' endif']
            elif r < 0.22: L.append(f' mov {rng.choice(R32)},[s1.x]' if ideal else f' mov {rng.choice(R32)},s1.x')
            elif r < 0.30 and fpu:
                L.append(' ' + rng.choice(['finit', 'fld1', 'fldpi', 'faddp st(1),st', 'fwait', 'fsqrt', 'fsincos', 'fnstsw ax',
                                     *(['fmul [dword v0]', 'fstp [qword tab]', 'fild [dword v0]'] if ideal else ['fmul dword ptr v0', 'fstp qword ptr tab', 'fild dword ptr v0'])]))
            else: L.append(' ' + instr(labels))
    L += ['done:', ' call ExitProcess stdcall,0', 'later equ 1234h']
    uses = rng.choice(['', 'uses ebx, esi, edi'])
    if ideal:
        L += [f'proc worker stdcall', f' {uses}', ' arg first:dword, second:dword, third:dword', ' local tmp:dword, spare:byte:12', ' mov eax,[first]', ' add eax,[second]',
              ' mov [tmp],eax', ' lea edx,[spare]', ' mov ecx,[third]', ' ret', 'endp worker']
    else:
        L += ['worker proc stdcall', f' {uses}', ' arg first:dword, second:dword, third:dword', ' local tmp:dword, spare:byte:12 = size_locals',
              ' mov eax,first', ' add eax,second', ' mov tmp,eax', ' lea edx,spare', ' mov ecx,third', ' ret', 'worker endp']
    L.append('fwdbyte db 5')
    if broken:
        bad = rng.choice([' mov eax,bl', ' jmp nowhere', ' frob eax', ' mov [ebx],1', ' push al', ' db 300', 'start: nop', ' .err', ' if', ' mov ax,[zz]'])
        L.insert(L.index('done:'), bad)
    L.append('end start')
    return ideal, L


for k in range(o.count):
    rng = random.Random(f'{o.seed}/{k}')
    d = f'{o.out}/A{k:04d}'; os.makedirs(d)
    ideal, lines = (flat_program if o.flat else program)(rng, k, k % 4 == 3)
    name = rng.choice(['t', 'main', 'mod_1', 'longname'])
    for fname, body in ((f'{name}.asm', lines), ('inc.asm', ((['masm'] if ideal else []) + INCLUDE + (['ideal'] if ideal else [])))):
        with open(f'{d}/{fname.upper()}', 'w', newline='\r\n') as f: f.write('\n'.join(body) + '\n')
    options = OPTIONS32 if o.flat else OPTIONS
    opt = options[k % len(options)]
    target = name if rng.random() < 0.5 else f'{name},out'
    if '/l' in opt: target += rng.choice([',,', ',out,list']) if ',' not in target else ',list'
    if '/c' in opt: target = f'{name},{name},{name},{name}'
    with open(f'{d}/ARGS', 'w') as f: f.write(f'{opt} {target}'.strip() + '\n')
print(f'{o.count} jobs in {o.out}')
