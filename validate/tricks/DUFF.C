/* Trick: Duff's device for unrolled block copies.
 * Why: Tom Duff's switch-into-loop device was the standard way to unroll screen blits and buffer copies
 *      in 1990-1993 C, where a jump table entry point lands inside the loop body.
 */
#include <stdio.h>

static void duffcopy(unsigned char *to, const unsigned char *from, int count)
{
    int n;

    n = (count + 7) / 8;
    switch (count % 8) {
    case 0: do { *to++ = *from++;
    case 7:      *to++ = *from++;
    case 6:      *to++ = *from++;
    case 5:      *to++ = *from++;
    case 4:      *to++ = *from++;
    case 3:      *to++ = *from++;
    case 2:      *to++ = *from++;
    case 1:      *to++ = *from++;
            } while (--n > 0);
    }
}

int main(void)
{
    unsigned char src[21];
    unsigned char dst[21];
    int i;
    unsigned int sum;

    for (i = 0; i < 21; i++) {
        src[i] = (unsigned char)(i * 7);
        dst[i] = 0;
    }
    duffcopy(dst, src, 21);
    sum = 0;
    for (i = 0; i < 21; i++) {
        sum += dst[i];
    }
    printf("duff sum %u last %u\n", sum, (unsigned)dst[20]);
    return (int)(sum & 0x7F);
}
