; A 16-bit DPMI client for tools/selftest_dpmi.py that hands the host an address outside its segment or outside memory.
; One case an assembly: nasm -f bin -DCASE=n. The exit code says what the host did; 0 means it let the access pass.
        bits 16
        org 0
start:  mov bx,400h
        mov ah,4ah
        int 21h
        mov ax,cs
        mov ds,ax
        mov ax,1687h
        int 2fh
        mov [entry],di
        mov [entry+2],es
        xor ax,ax
        call far [entry]
; SI: a selector over the 16 bytes at buf, limit 0fh
        mov bx,ds
        mov ax,6
        int 31h
        add dx,buf
        adc cx,0
        mov [bufat],dx
        mov [bufat+2],cx
        xor ax,ax
        mov cx,1
        int 31h
        mov si,ax
        mov bx,ax
        mov ax,7
        mov cx,[bufat+2]
        mov dx,[bufat]
        int 31h
        mov ax,8
        xor cx,cx
        mov dx,0fh
        int 31h
%if CASE = 1                            ; a base outside memory is refused (8025h, invalid linear address)
        mov ax,7
        mov bx,si
        mov cx,0ffffh
        xor dx,dx
        int 31h
        jnc done
        cmp ax,8025h
        jne done
        mov ax,4c05h
        int 21h
%elif CASE = 2                          ; the same base written into the LDT itself, then used
        xor ax,ax
        mov cx,1
        int 31h
        mov di,ax
        mov bx,ax
        mov ax,7
        mov cx,12h
        xor dx,dx
        int 31h
        mov ax,8
        xor cx,cx
        mov dx,0ffffh
        int 31h
        mov es,di
        mov bx,si
        and bx,0fff8h
        mov word [es:bx+2],0
        mov byte [es:bx+4],0ffh
        mov byte [es:bx+7],0ffh
        mov es,si
        mov bx,cs
        xor di,di
        mov ax,0bh
        int 31h
%elif CASE = 3                          ; a descriptor stored behind the limit
        mov es,si
        mov di,100h
        mov bx,cs
        mov ax,0bh
        int 31h
%elif CASE = 4 || CASE = 5              ; 100 bytes read into, or written from, a segment of 16: 16 move
        mov ah,3ch
        xor cx,cx
        mov dx,name
        int 21h
        mov bx,ax
        mov ah,40h
        mov cx,100
        mov dx,start
        int 21h
        mov ax,4200h
        xor cx,cx
        xor dx,dx
        int 21h
        mov ds,si
%if CASE = 4
        mov ah,3fh
%else
        mov ah,40h
%endif
        mov cx,100
        xor dx,dx
        int 21h
        mov ah,4ch
        int 21h
%elif CASE = 6                          ; a name that does not end inside its segment
        mov es,si
        mov di,0
        mov cx,16
        mov al,'A'
        rep stosb
        mov ds,si
        xor dx,dx
        mov ah,41h
        int 21h
%elif CASE = 7                          ; free memory information, 48 bytes
        mov es,si
        xor di,di
        mov ax,500h
        int 31h
%elif CASE = 8                          ; a transfer area of 16 bytes, then a search that fills 43
        push ds
        mov ds,si
        xor dx,dx
        mov ah,1ah
        int 21h
        pop ds
        mov ah,4eh
        xor cx,cx
        mov dx,all
        int 21h
%elif CASE = 9                          ; the register structure of 0300h, 50 bytes
        mov es,si
        xor di,di
        mov ax,300h
        mov bx,21h
        xor cx,cx
        int 31h
%elif CASE = 11                         ; a segment that is not there holds any base, and cannot become present with it
        mov ax,9
        mov bx,si
        mov cx,72h
        int 31h
        mov ax,7
        mov cx,58fh
        mov dx,2d0h
        int 31h
        jc done
        mov ax,9
        mov cx,0f2h
        int 31h
        jnc done
        cmp ax,8025h
        jne done
        mov ax,4c05h
        int 21h
%elif CASE = 10                         ; a child's command tail behind the limit
        mov [execblk+2],word 100h
        mov [execblk+4],si
        push ds
        pop es
        mov bx,execblk
        mov dx,name
        mov ax,4b00h
        int 21h
%endif
done:   mov ax,4c00h
        int 21h
name    db 'BOUNDS.BIN',0
all     db '*.*',0
execblk dw 0,0,0,0,0,0,0
entry   dw 0,0
bufat   dw 0,0
        align 16
buf     times 16 db 0
        times 256 db 0
