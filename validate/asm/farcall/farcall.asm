; corpus: far procedures and segment directives, 16-bit, standalone
; exercises: two segments with ASSUME, a FAR procedure called from another segment, a near call, a far return,
;            a far jump through a memory operand, a DW table of offsets
; takes: MASM 5.1 and later, ML, TASM 3 and later (the segment syntax used here is common to them)
; needs: asm
; bits: 16
; status: not assembled by anything yet
.model large
.stack 256
.data
table   dw offset one, offset two
.code
main_seg SEGMENT
        ASSUME cs:main_seg
start:
        mov ax, @data
        mov ds, ax
        call FAR PTR helper
        call near_part
        jmp FAR PTR tail
near_part PROC NEAR
        mov bx, 3
        ret
near_part ENDP
main_seg ENDS

helper_seg SEGMENT
        ASSUME cs:helper_seg
helper PROC FAR
        mov ax, 12h
        retf
helper ENDP
helper_seg ENDS

tail_seg SEGMENT
        ASSUME cs:tail_seg
tail:   mov ax, 4C00h
        int 21h
one:    nop
two:    nop
tail_seg ENDS
END start
