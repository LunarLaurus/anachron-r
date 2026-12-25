#include "sorts.h"

#define SMALL 12

static char *at(char *p, long i, long size)
{
    return p + i * size;
}

static void insertion(char *p, long lo, long hi, long size, cmpfn cmp)
{
    long i, j;

    for (i = lo + 1; i <= hi; i++) {
        for (j = i; j > lo && cmp(at(p, j - 1, size), at(p, j, size)) > 0; j--)
            el_swap(at(p, j - 1, size), at(p, j, size), size);
    }
}

/* Sorts lo..hi inclusive. The smaller side is always recursed into, so the
   recursion depth stays logarithmic even on unlucky input. */
static void quick_range(char *p, long lo, long hi, long size, cmpfn cmp)
{
    long mid, i, j;
    char *pivot;

    while (hi - lo > SMALL) {
        mid = lo + (hi - lo) / 2;
        /* median of three leaves lo <= mid <= hi */
        if (cmp(at(p, mid, size), at(p, lo, size)) < 0)
            el_swap(at(p, mid, size), at(p, lo, size), size);
        if (cmp(at(p, hi, size), at(p, lo, size)) < 0)
            el_swap(at(p, hi, size), at(p, lo, size), size);
        if (cmp(at(p, hi, size), at(p, mid, size)) < 0)
            el_swap(at(p, hi, size), at(p, mid, size), size);
        el_swap(at(p, mid, size), at(p, hi - 1, size), size);
        pivot = at(p, hi - 1, size);

        i = lo;
        j = hi - 1;
        for (;;) {
            do {
                i++;
            } while (cmp(at(p, i, size), pivot) < 0);
            do {
                j--;
            } while (cmp(pivot, at(p, j, size)) < 0);
            if (i >= j)
                break;
            el_swap(at(p, i, size), at(p, j, size), size);
        }
        el_swap(at(p, i, size), at(p, hi - 1, size), size);

        if (i - lo < hi - i) {
            quick_range(p, lo, i - 1, size, cmp);
            lo = i + 1;
        } else {
            quick_range(p, i + 1, hi, size, cmp);
            hi = i - 1;
        }
    }
    insertion(p, lo, hi, size, cmp);
}

void quick_sort(void *base, long n, long size, cmpfn cmp)
{
    if (n < 2)
        return;
    quick_range((char *)base, 0L, n - 1, size, cmp);
}
