/* Trick: huge pointer indexing across 64K segment boundaries.
 * Why: programmers in 1990-1993 declared buffers over 64K with __huge so arrays could span segments.
 *      Each step of a __huge pointer must renormalise the segment, which the helper code has to do exactly.
 */
#include <stdio.h>

#define RECORDS 3000

struct rec {
    int key;
    char pad[30];
};

static struct rec __huge *table;

int main(void)
{
    long i;
    long sum;
    struct rec __huge *p;

    table = (struct rec __huge *)0;
    p = table;
    sum = 0L;
    for (i = 0; i < 10; i++) {
        p = p + 1;
        sum += (long)(unsigned long)p;
    }
    printf("sizeof %u\n", (unsigned)sizeof(struct rec));
    printf("diff %ld\n", (long)((struct rec __huge *)&table[RECORDS] - &table[0]));
    printf("sum %ld\n", sum & 0xFFFFL);
    return 0;
}
