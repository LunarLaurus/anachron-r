#!/usr/bin/env python3
"""Jobs for MASM (ML.EXE): fixed hand-written sources, and each source of validate/asm as OMF and as COFF.
    masm_jobs.py OUT
The job err has mistakes in it on purpose and the job fatal names a missing file, so that the reports are compared too.
The job zirepro is the smallest source found for the open /Zi difference (docs/quirks.md): it is expected to differ."""
import argparse, glob, os, shutil

a = argparse.ArgumentParser()
a.add_argument('out')
o = a.parse_args()

# 32-bit: STRUC, a macro, data, PROC with arguments and locals, INVOKE, .IF and .WHILE, REPT, FOR, a long jump
BASIC = r""".586
.model flat, stdcall
option casemap:none

POINT   struct
  x     dd ?
  y     dd ?
POINT   ends

ADDM    macro dst, src
        mov eax, src
        add dst, eax
        endm

.const
msg     db "hello, world", 13, 10, 0
.data
pts     POINT <1,2>, <3,4>, <5,6>
count   dd ($ - pts) / sizeof POINT
table   dd offset first, offset second
buf     db 64 dup (0AAh)
.data?
scratch dd 128 dup (?)
.code
first   proc uses esi edi, a:DWORD, b:DWORD
        local total:DWORD, tmp[4]:BYTE
        mov total, 0
        mov ecx, a
        xor esi, esi
@@:     ADDM total, pts[esi*8].x
        inc esi
        dec ecx
        jnz @B
        lea edi, tmp
        mov byte ptr [edi], 1
        mov eax, total
        add eax, b
        ret
first   endp

second  proc c public
        invoke first, 3, 4
        .if eax == 0 || eax > 100
            mov eax, 1
        .elseif eax < 10
            .repeat
                inc eax
            .until eax >= 10
        .else
            .while eax
                dec eax
            .endw
        .endif
        i = 0
        rept 5
            add eax, i
            i = i + 1
        endm
        for reg, <eax, ebx, ecx, edx>
            push reg
        endm
        for reg, <edx, ecx, ebx, eax>
            pop reg
        endm
        jmp forward
        db 200 dup (90h)
forward:
        cpuid
        ret
second  endp
        end
"""

# REAL4, REAL8 and REAL10 constants at their limits, x87, MMX and SSE instructions
FPU = r""".686
.mmx
.xmm
.model flat, c
.data
r4      real4 0.1, 1.0e38, 1.17549435e-38, 3.14159265358979323846, -2.5, 16777217.0
r8      real8 0.1, 1.0e308, 2.2250738585072014e-308, 3.14159265358979323846, 9007199254740993.0
r10     real10 0.1, 1.0e4932, 3.14159265358979323846, 2.718281828459045235360, 1.0e-4931
hexr    real4 3F800000r
q       dq 123456789012345.678
t       tbyte 1234567890123456
e       equ 1.5
dd1     dd 2.5
bcd     dt 123456789012345678
.code
f       proc x:REAL4, y:REAL8
        fld x
        fadd y
        fld r10[10]
        fmulp st(1), st
        fldpi
        faddp st(1), st
        fsqrt
        fstp r8[8]
        movss xmm0, r4[4]
        addps xmm0, xmm1
        movq mm0, q
        emms
        ret
f       endp
        end
"""

DOS16 = r"""        .8086
        .model small
        .stack 100h
        .data
msg     db 'DOS', 24h
vec     dw 10 dup (?)
        .code
start   proc
        mov ax, @data
        mov ds, ax
        mov dx, offset msg
        mov ah, 9
        int 21h
        mov cx, lengthof vec
        mov bx, offset vec
l1:     mov [bx], cx
        add bx, type vec
        loop l1
        call far ptr other
        mov ax, 4C00h
        int 21h
start   endp
other   proc far
        retf
other   endp
        end start
"""

INCLUDING = r""".386
.model flat
include defs.inc
.data
v   dd CONSTX, ELEMS DUP (7)
.code
public _g
_g:     incm
        add eax, CONSTX
        ret
end
"""

INCLUDED = 'CONSTX equ 1234h\r\nincm macro\r\n  inc eax\r\nendm\r\n'

ERRORS = r""".386
.model flat
.code
x:      mov eax, bl
        jmp nowhere
        frobnicate
        add [eax], 1
        end
"""

ZIREPRO = r""".586
.model flat, stdcall
.data
v dd 1
.code
p proc a:DWORD
ret
p endp
end
"""

JOBS = [('omf', '/c t.asm', BASIC), ('coff', '/c /coff t.asm', BASIC), ('coffzi', '/c /coff /Zi /Zd t.asm', BASIC),
        ('omfzi', '/c /Zi /Sa t.asm', BASIC), ('fpu', '/c /coff t.asm', FPU), ('fpuomf', '/c t.asm', FPU),
        ('dos16', '/c /W3 t.asm', DOS16), ('inc', r'/c /coff /DELEMS=4 /Cp /Ic:\INCLUDE t.asm', INCLUDING),
        ('err', '/c /coff t.asm', ERRORS), ('fatal', '/c missing.asm', None), ('zirepro', '/c /Zi t.asm', ZIREPRO)]

def write(path, text):
    with open(path, 'w', newline='') as f: f.write(text)

def job(name, args):
    d = f'{o.out}/{name}'; os.makedirs(d)
    write(f'{d}/ARGS', args + '\n')
    return d

for name, args, source in JOBS:
    d = job(name, args)
    if source is not None: write(f'{d}/t.asm', source)
    if source is INCLUDING: write(f'{d}/defs.inc', INCLUDED)

corpus = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'validate', 'asm', '*', '*.asm')))
for source in corpus:
    base = os.path.splitext(os.path.basename(source))[0]
    for form, flags in (('omf', '/c'), ('coff', '/c /coff')):
        d = job(f'{base}-{form}', f'{flags} {base}.asm')
        for path in glob.glob(os.path.dirname(source) + '/*'): shutil.copy(path, d)
print(f'{len(JOBS) + 2 * len(corpus)} jobs in {o.out}')
