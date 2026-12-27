/* regression: qsort on records with equal keys; the order of the ties is the library's own */
#include <stdio.h>
#include <stdlib.h>
struct rec { int key; int id; };
static int by_key(const void *a, const void *b)
{
    const struct rec *x = a, *y = b;
    return x->key - y->key;
}
int main(void)
{
    struct rec r[12];
    int i;
    for (i = 0; i < 12; i++) { r[i].key = i % 3; r[i].id = i; }
    qsort(r, 12, sizeof(r[0]), by_key);
    for (i = 0; i < 12; i++) printf("%d:%d ", r[i].key, r[i].id);
    printf("\n");
    return 0;
}
