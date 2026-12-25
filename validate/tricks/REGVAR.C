/* Trick: register variables in the innermost loop of a fill or sum routine.
 * Why: 1990-1993 programmers declared loop counters and pointers as register so the compiler kept them in
 *      CPU registers, which mattered on 8086 and 386 machines when every memory operand cost cycles.
 */
#include <stdio.h>

static unsigned int fillsum(unsigned char *buf, unsigned int count)
{
    register unsigned int i;
    register unsigned char *p;
    register unsigned int acc;

    acc = 0;
    p = buf;
    for (i = 0; i < count; i++) {
        *p = (unsigned char)(i * 5);
        acc += *p;
        p++;
    }
    return acc;
}

int main(void)
{
    unsigned char buffer[64];
    unsigned int total;

    total = fillsum(buffer, 64);
    printf("fill %u last %u\n", total, (unsigned)buffer[63]);
    return (int)(total & 0x7F);
}
