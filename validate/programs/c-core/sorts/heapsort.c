#include "sorts.h"

void el_swap(char *a, char *b, long size)
{
    long k;

    for (k = 0; k < size; k++) {
        char t = a[k];
        a[k] = b[k];
        b[k] = t;
    }
}

void el_copy(char *dst, const char *src, long size)
{
    long k;

    for (k = 0; k < size; k++)
        dst[k] = src[k];
}

/* Sifts the element at root down inside the heap of end elements. The
   larger child is chosen first, so equal children do not cause swaps. */
static void sift_down(char *p, long root, long end, long size, cmpfn cmp)
{
    long child;

    while ((child = 2 * root + 1) < end) {
        if (child + 1 < end && cmp(p + (child + 1) * size, p + child * size) > 0)
            child++;
        if (cmp(p + root * size, p + child * size) >= 0)
            return;
        el_swap(p + root * size, p + child * size, size);
        root = child;
    }
}

void heap_sort(void *base, long n, long size, cmpfn cmp)
{
    char *p = (char *)base;
    long start, end;

    if (n < 2)
        return;
    for (start = n / 2 - 1; start >= 0; start--)
        sift_down(p, start, n, size, cmp);
    for (end = n - 1; end > 0; end--) {
        el_swap(p, p + end * size, size);
        sift_down(p, 0, end, size, cmp);
    }
}
