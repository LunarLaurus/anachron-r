; A 16-bit DPMI 0.9 client for tools/selftest_dpmi.py: one word per answer goes to DPMI.BIN. Expected values are in the
; test, from the DPMI specification. nasm -f bin, loaded at offset 0 of one segment (the test adds the MZ header).
        bits 16
        org 0
%macro  answer 0                        ; AX is the next word of the results
        mov di,[next]
        mov [di],ax
        add word [next],2
%endmacro
start:  mov bx,400h                     ; give back the rest of memory, for the program started at the end
        mov ah,4ah
        int 21h
        mov ax,cs
        mov ds,ax
        mov [rmseg],ax
        mov word [next],results
        mov ax,1687h
        int 2fh
        mov [entry],di
        mov [entry+2],es
        answer                          ; 1. a server is there: 0
        mov ax,si
        answer                          ; 2. paragraphs to set aside: the calibrated figure, docs/quirks.md
        xor ax,ax
        call far [entry]
        mov ax,0
        adc ax,0
        answer                          ; 3. switched: carry clear
        mov [pmds],ds
        mov [pmcs],cs
        mov [pmss],ss
        mov ax,cs
        and ax,7
        answer                          ; 4. an LDT selector of ring 3: 7
        mov bx,cs
        mov ax,6
        int 31h
        mov ax,[rmseg]
        shl ax,4
        sub ax,dx
        answer                          ; 5. CS starts at the real-mode segment: 0
        mov ah,62h
        int 21h
        mov es,bx
        mov ax,[es:0]
        answer                          ; 6. ah=62 gives a selector for the PSP: it starts with int 20h
; extended memory behind a descriptor
        mov ax,501h
        xor bx,bx
        mov cx,2000h
        int 31h
        mov [block],cx
        mov [block+2],bx
        xor ax,ax
        mov cx,1
        int 31h
        mov si,ax
        mov bx,ax
        mov ax,7
        mov cx,[block+2]
        mov dx,[block]
        int 31h
        mov ax,8
        xor cx,cx
        mov dx,1fffh
        int 31h
        mov [blocksel],si
        mov es,si
        mov word [es:1ffeh],1234h
        mov ax,[es:1ffeh]
        answer                          ; 7. written and read back
        lsl ax,si
        answer                          ; 8. its limit
; a segment that is not there, twice: the handler makes it present
        mov ax,203h
        mov bl,0bh
        mov cx,cs
        mov dx,absent
        int 31h
        xor ax,ax
        mov cx,1
        int 31h
        mov [npsel],ax
        mov bx,ax
        mov ax,7
        xor cx,cx
        mov dx,[rmseg]
        rol dx,4
        mov cl,dl
        and cl,15
        and dl,0f0h
        int 31h
        mov ax,8
        xor cx,cx
        mov dx,0ffffh
        int 31h
        mov word [rounds],2
again:  mov bx,[npsel]
        mov ax,9
        mov cx,7ah                      ; code, ring 3, not present
        int 31h
        mov ax,[npsel]
        mov [farptr+2],ax
        mov word [farptr],there
        call far [farptr]
        dec word [rounds]
        jnz again
        mov ax,[calls]
        answer                          ; 9. both calls arrived
        mov ax,[faults]
        answer                          ; 10. after one fault each
        mov ax,[error]
        xor ax,[npsel]
        answer                          ; 11. the error code names the selector, without the ring: 3
; DOS with pointers in selectors, and a hooked vector that passes on
        mov ah,3ch
        xor cx,cx
        mov dx,name
        int 21h
        mov [handle],ax
        mov ax,204h
        mov bl,21h
        int 31h
        mov [old21],dx
        mov [old21+2],cx
        mov ax,205h
        mov bl,21h
        mov cx,cs
        mov dx,hook21
        int 31h
        mov ah,0eeh
        int 21h
        answer                          ; 12. the hook answered
        mov ax,3000h
        int 21h
        answer                          ; 13. anything else reaches DOS 5.0
; interrupt and procedure in real mode
        push ds
        pop es
        mov word [regs+28],3000h
        mov di,regs
        mov ax,300h
        mov bx,21h
        xor cx,cx
        int 31h
        mov ax,[regs+28]
        answer                          ; 14. DOS version through 0300h
        mov di,regs
        mov word [regs+16],2            ; BX
        mov ax,[rmseg]
        mov [regs+44],ax
        mov word [regs+42],rmproc
        mov ax,301h
        xor bx,bx
        xor cx,cx
        int 31h
        mov ax,[regs+28]
        answer                          ; 15. the real-mode procedure added BX
; the raw mode switch, there and back
        mov ax,306h
        int 31h
        mov [to_pm],cx
        mov [to_pm+2],bx
        mov [to_rm],di
        mov [to_rm+2],si
        mov [savesp],sp
        mov ax,[rmseg]
        mov cx,ax
        mov dx,ax
        mov bx,sp
        mov si,ax
        mov di,in_rm
        jmp far [to_rm]
in_rm:  mov ax,cs
        sub ax,[rmseg]
        answer                          ; 16. real mode: CS is the segment again, 0
        mov ax,[pmds]
        mov cx,ax
        mov dx,[pmss]
        mov bx,[savesp]
        mov si,[pmcs]
        mov di,in_pm
        jmp far [to_pm]
in_pm:  mov ax,cs
        xor ax,[pmcs]
        answer                          ; 17. and back: 0
; a descriptor changed while a segment register holds it: the register sees the change after int 31h
        xor ax,ax
        mov cx,1
        int 31h
        mov bx,ax
        mov es,ax
        mov ax,7
        mov cx,[block+2]
        mov dx,[block]
        int 31h
        mov ax,8
        xor cx,cx
        mov dx,1fffh
        int 31h
        mov word [es:10h],4321h
        mov es,[blocksel]
        mov ax,[es:10h]
        answer                          ; 18. written where the new base says
; what Borland's run-time manager asks besides
        int 11h
        answer                          ; 19. equipment
        mov ah,2bh
        mov cx,4445h
        mov dx,5351h
        mov al,1
        int 21h
        xor ah,ah
        answer                          ; 20. no DESQview: a set-date with no such date is refused
        mov ax,5801h
        mov bx,2
        int 21h
        mov ax,5800h
        int 21h
        answer                          ; 21. the allocation strategy is kept
        mov ax,5801h
        xor bx,bx
        int 21h
; a program started from protected mode. It calls int 2Fh with a function nobody answers, then leaves with 7
        mov ah,3ch
        xor cx,cx
        mov dx,child
        int 21h
        mov bx,ax
        mov ah,40h
        mov cx,childlen
        mov dx,childcode
        int 21h
        mov ah,3eh
        int 21h
        push ds
        pop es
        mov [execblk+4],ds
        mov bx,execblk
        mov dx,child
        mov ax,4b00h
        int 21h
        mov ax,0
        adc ax,0
        answer                          ; 22. it ran and came back: carry clear
        mov ah,4dh
        int 21h
        answer                          ; 23. its exit code: 7
        push ds
        pop es
        mov bx,execblk
        mov dx,absentname
        mov ax,4b00h
        int 21h
        answer                          ; 24. no such program: 2
        mov ah,40h
        mov bx,[handle]
        mov cx,[next]
        sub cx,results
        mov dx,results
        int 21h
        mov ax,4c00h
        int 21h

there:  inc word [calls]
        retf
absent: push bp
        mov bp,sp
        push ax
        push bx
        push cx
        inc word [faults]
        mov ax,[bp+6]
        mov [error],ax
        mov bx,ax
        or bx,3
        mov ax,9
        mov cx,0fah
        int 31h
        pop cx
        pop bx
        pop ax
        pop bp
        retf
hook21: cmp ah,0eeh
        jne .on
        mov ax,5555h
        iret
.on:    jmp far [cs:old21]
rmproc: mov ax,1111h
        add ax,bx
        retf

name    db 'DPMI.BIN',0
child   db 'CHILD.EXE',0
absentname db 'NOSUCH.EXE',0
childcode: db 'MZ'                     ; an MZ header of 32 bytes, then: mov ax,0fb43h; int 2fh; mov ax,4c07h; int 21h
        dw 42,1,0,2,10h,0ffffh,0,100h,0,0,0,1ch,0
        times 4 db 0
        db 0b8h,43h,0fbh,0cdh,2fh,0b8h,07h,4ch,0cdh,21h
childlen equ $-childcode
tail    db 0,13
execblk dw 0,tail,0,0,0,0,0
rmseg   dw 0
next    dw 0
entry   dw 0,0
pmds    dw 0
pmcs    dw 0
pmss    dw 0
block   dw 0,0
npsel   dw 0
blocksel dw 0
farptr  dw 0,0
rounds  dw 0
calls   dw 0
faults  dw 0
error   dw 0
handle  dw 0
old21   dw 0,0
savesp  dw 0
to_pm   dw 0,0
to_rm   dw 0,0
regs    times 25 dw 0
results times 32 dw 0
