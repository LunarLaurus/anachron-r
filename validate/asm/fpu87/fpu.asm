; corpus: x87 instructions in MASM syntax, standalone (no C)
; exercises: .8087 directive, fld and fstp of single, double and 80-bit reals, fild and fistp, fadd, fmul, fdiv,
;            fcompp with fstsw ax and sahf for a branch, fchs, fabs
; takes: MASM 5.1 and later (the .8087 directive is needed), ML. TASM 3 and 4 take the same lines; not checked.
; needs: asm
; bits: 16
; status: not assembled by anything yet
.8087
.model small
.stack 256
.data
sg      dd 1.5
db1     dq 2.25
ext     dt 3.0
whole   dw 7
res     dq ?
.code
start:
        mov ax, @data
        mov ds, ax
        fld sg
        fld db1
        fadd
        fstp res
        fild whole
        fchs
        fabs
        fistp whole
        fld ext
        fld1
        fdiv
        fstp res
        fld db1
        fld sg
        fcompp
        fstsw ax
        sahf
        jb below
        mov ax, 1
        jmp done
below:  mov ax, 2
done:   mov ax, 4C00h
        int 21h
end start
