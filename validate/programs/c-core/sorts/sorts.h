#ifndef SORTS_H
#define SORTS_H

/* Generic sorts over arrays of any element size. The comparator takes
   pointers to two elements, like the library qsort does. */

typedef int (*cmpfn)(const void *, const void *);

/* Swaps and copies one element of size bytes. */
void el_swap(char *a, char *b, long size);
void el_copy(char *dst, const char *src, long size);

void heap_sort(void *base, long n, long size, cmpfn cmp);
void quick_sort(void *base, long n, long size, cmpfn cmp);

/* tmp must hold n elements. The sort is stable. */
void merge_sort(void *base, void *tmp, long n, long size, cmpfn cmp);

#endif
