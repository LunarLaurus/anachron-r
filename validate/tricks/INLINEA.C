/* Trick: inline _asm blocks for a few instructions C cannot express.
 * Why: 1990-1993 programmers used _asm inside C functions to read the flags register, swap bytes or issue
 *      a single BIOS interrupt. This case is a compiler test, so _asm is allowed here.
 */
#include <stdio.h>

static unsigned int swapbytes(unsigned int value)
{
    unsigned int result;

    _asm {
        mov ax, value
        xchg al, ah
        mov result, ax
    }
    return result;
}

static unsigned int addcarry(unsigned int a, unsigned int b)
{
    unsigned int r;

    _asm {
        mov ax, a
        add ax, b
        mov r, ax
    }
    return r;
}

int main(void)
{
    unsigned int s;
    unsigned int t;

    s = swapbytes(0x1234);
    t = addcarry(0xFFFF, 2);
    printf("swap %04X add %04X\n", s, t);
    return (int)(s & 0x7F);
}
