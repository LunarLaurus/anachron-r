; Asks the DOS services the 16-bit tools depend on and writes each answer to PROBE.BIN as words. The same program
; runs under DOSBox and under native/dos16.c; the two files must be equal. Build: nasm -f bin (wrapped in an MZ
; header by tools/selftest.py, so offsets start at 0 and CS = DS after the first instructions).
bits 16
org 0
%macro dos 1
        mov ax, %1
        int 21h
%endmacro
%macro put 1                            ; append a word to the report
        mov di, [used]
        mov word [report+di], %1
        add word [used], 2
%endmacro
%macro result 0                         ; carry, then AX if it failed, else 0
        mov bx, 0
        jnc %%ok
        mov bx, ax
%%ok:   put bx
%endmacro

start:  mov ax, cs
        mov ds, ax
        cld

; 1. handles 3..19 at startup: AUX and PRN are open devices, the rest are closed (error 6)
        mov si, 3
h_next: mov bx, si
        xor dx, dx
        dos 4400h
        jc h_bad
        and dx, 80h
        put dx
        jmp h_step
h_bad:  put ax
h_step: inc si
        cmp si, 20
        jb h_next

; 2. a program's first own handle, and the next
        mov dx, fname
        xor cx, cx
        dos 3c00h
        put ax
        mov [f], ax
        mov bx, ax
        dos 4500h
        put ax
        mov bx, ax
        dos 3e00h
        result

; 3. write ten bytes, cut at four with a zero-length write, read the size back
        mov bx, [f]
        mov cx, 10
        mov dx, fname
        dos 4000h
        put ax
        mov bx, [f]
        xor cx, cx
        mov dx, 4
        dos 4200h
        mov bx, [f]
        xor cx, cx
        dos 4000h
        result
        mov bx, [f]
        xor cx, cx
        xor dx, dx
        dos 4202h
        put ax
        mov bx, [f]
        dos 3e00h
        result
        mov bx, [f]                     ; closing it again fails
        dos 3e00h
        result

; 4. a missing file, and the extended error that goes with it
        mov dx, missing
        dos 3d00h
        result
        xor bx, bx
        dos 5900h
        put ax
        mov ax, cs
        mov ds, ax
        mov dx, missing
        xor cx, cx
        dos 4e00h
        result

; 5. the double-byte lead-byte table is empty under code page 437
        dos 6300h
        mov ax, [si]
        push cs
        pop ds
        put ax

; 6. DOS version
        dos 3000h
        put ax

; 7. memory: asking for too much fails with error 8
        mov bx, 0ffffh
        dos 4800h
        result

; 8. the handle table holds 20: count the opens that succeed, and the error that ends them
        xor si, si
o_next: mov dx, fname
        dos 3d00h
        jc o_done
        inc si
        cmp si, 60
        jb o_next
o_done: result                  ; first, while the carry is still the failed open's
        put si

; 9. raising the table allows more
        mov bx, 40
        dos 6700h
        result
        mov dx, fname
        dos 3d00h
        result

        mov dx, outname
        xor cx, cx
        dos 3c00h
        mov bx, ax
        mov cx, [used]
        mov dx, report
        dos 4000h
        dos 4c00h

fname   db 'T.TMP', 0
missing db 'NOSUCH.XYZ', 0
outname db 'PROBE.BIN', 0
f       dw 0
used    dw 0
report  times 128 dw 0
