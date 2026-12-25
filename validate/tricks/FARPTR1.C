/* Trick: far pointer arithmetic and segment normalisation.
 * Why: DOS programmers walked video memory with __far pointers and renormalised them, so the offset never
 *      wrapped past 64K. Far pointer arithmetic moves only the offset, so the segment must be fixed up by hand.
 */
#include <dos.h>
#include <stdio.h>

#define MK_FP(seg, off) ((void __far *)(((unsigned long)(seg) << 16) | (unsigned)(off)))

static void __far *normalise(void __far *p)
{
    unsigned long linear;

    linear = ((unsigned long)FP_SEG(p) << 4) + (unsigned long)FP_OFF(p);
    return MK_FP((unsigned)(linear >> 4), (unsigned)(linear & 15UL));
}

int main(void)
{
    char __far *p;
    char __far *q;
    int i;
    unsigned long total;

    p = (char __far *)MK_FP(0x1000, 0xFFF0);
    for (i = 0; i < 8; i++) {
        p[i] = (char)i;
    }
    p += 0x0F;
    printf("raw offset %04X seg %04X\n", FP_OFF(p), FP_SEG(p));
    q = (char __far *)normalise(p);
    printf("normal offset %04X seg %04X\n", FP_OFF(q), FP_SEG(q));
    total = 0UL;
    for (i = 0; i < 8; i++) {
        total += (unsigned long)(unsigned char)p[i - 8];
    }
    printf("sum %lu\n", total);
    return (int)(total & 0x7F);
}
