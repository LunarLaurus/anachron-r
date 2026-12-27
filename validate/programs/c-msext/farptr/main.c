/* corpus: far and huge pointers and far data, 16-bit memory models
   exercises: a far array in static storage, a far pointer walking it, a huge pointer with arithmetic that stays inside
   one array, far pointers passed to functions, a near pointer converted to far, pointer comparison by offset
   the pointers themselves are never printed: only what they point to
   needs: c89-msext
   bits: 16 */
#include <stdio.h>

static long far values[300];
static long huge big[500];

static long far_total(long far *p, int n)
{
    long total = 0L;
    int i;

    for (i = 0; i < n; i++)
        total += p[i];
    return total;
}

static void fill(long huge *h, int n)
{
    int i;

    for (i = 0; i < n; i++)
        h[i] = (long)i * 3L;
}

int main(void)
{
    long far *p;
    long huge *h;
    long near_value = 77L;
    long far *from_near;
    int i;

    for (i = 0; i < 300; i++)
        values[i] = (long)i * (long)i;
    printf("far total %ld\n", far_total(values, 300));

    p = values + 10;
    printf("far at 10 %ld\n", *p);
    p += 5;
    printf("far at 15 %ld, back two %ld\n", *p, *(p - 2));
    printf("far compare %s\n", p > values ? "after" : "before");

    fill(big, 500);
    h = big;
    h += 499;
    printf("huge last %ld\n", *h);
    h -= 250;
    printf("huge middle %ld\n", *h);

    from_near = &near_value;
    printf("near as far %ld\n", *from_near);
    printf("sizes %d\n", (int)sizeof(values[0]));
    return 0;
}
