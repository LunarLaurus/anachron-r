; corpus: macros, LOCAL labels, REPT and a structure, MASM syntax, standalone
; exercises: a macro with parameters and a LOCAL label used twice, REPT to unroll, a STRUC with default values
;            read through a variable of that type, a conditional IF/ELSE on a numeric parameter
; takes: MASM 5.1 and later, ML. TASM takes this only in MASM mode, not checked.
; needs: asm
; bits: 16
; status: not assembled by anything yet
.model small
.stack 256
point   STRUC
px      dw 10
py      dw 20
point   ENDS

clampmax MACRO reg, limit
        LOCAL ok
        cmp reg, limit
        jbe ok
        mov reg, limit
ok:
        ENDM

        IF 0
debug_only EQU 1
        ELSE
debug_only EQU 0
        ENDIF

.data
origin  point <1, 2>
dflt    point <>
.code
start:
        mov ax, @data
        mov ds, ax
        mov ax, origin.px
        add ax, dflt.py
        clampmax ax, 25
        clampmax bx, 90
        clampmax cx, 90
        REPT 4
        inc ax
        ENDM
        mov bx, debug_only
        mov ax, 4C00h
        int 21h
end start
