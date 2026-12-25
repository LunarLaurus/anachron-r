#include "sorts.h"

/* Top down merge of p[lo..hi) using t as scratch. Ties take the element
   from the left run, which is what makes the sort stable. */
static void merge_range(char *p, char *t, long lo, long hi, long size,
                        cmpfn cmp)
{
    long mid, i, j, k;

    if (hi - lo < 2)
        return;
    mid = lo + (hi - lo) / 2;
    merge_range(p, t, lo, mid, size, cmp);
    merge_range(p, t, mid, hi, size, cmp);

    i = lo;
    j = mid;
    k = lo;
    while (i < mid && j < hi) {
        if (cmp(p + j * size, p + i * size) < 0) {
            el_copy(t + k * size, p + j * size, size);
            j++;
        } else {
            el_copy(t + k * size, p + i * size, size);
            i++;
        }
        k++;
    }
    while (i < mid) {
        el_copy(t + k * size, p + i * size, size);
        i++;
        k++;
    }
    while (j < hi) {
        el_copy(t + k * size, p + j * size, size);
        j++;
        k++;
    }
    for (k = lo; k < hi; k++)
        el_copy(p + k * size, t + k * size, size);
}

void merge_sort(void *base, void *tmp, long n, long size, cmpfn cmp)
{
    merge_range((char *)base, (char *)tmp, 0L, n, size, cmp);
}
