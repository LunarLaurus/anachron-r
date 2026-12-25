/* Trick: MK_FP, FP_SEG and FP_OFF style macros.
 * Why: DOS programmers built far pointers from a segment and offset pair to reach BIOS data areas
 *      at fixed addresses such as 0040:006C, the BIOS tick counter. The macros are defined by hand here.
 */
#include <dos.h>
#include <stdio.h>

#define MK_FP(seg, off) ((void __far *)(((unsigned long)(seg) << 16) | (unsigned)(off)))
#define SEG_OF(p) FP_SEG(p)
#define OFF_OF(p) FP_OFF(p)

int main(void)
{
    unsigned long __far *ticks;
    void __far *bios;
    unsigned int seg;
    unsigned int off;

    bios = MK_FP(0x0040, 0x006C);
    seg = SEG_OF(bios);
    off = OFF_OF(bios);
    ticks = (unsigned long __far *)bios;
    printf("bios %04X:%04X\n", seg, off);
    printf("same %d\n", (int)(bios == (void __far *)ticks));
    printf("ticks pointer set %d\n", (int)(ticks != (unsigned long __far *)0));
    return (int)(off & 0xFF);
}
