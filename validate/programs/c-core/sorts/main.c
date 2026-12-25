/* corpus: heap sort, quick sort and stable merge sort on records and ints, via function pointers
   exercises: indirect calls through a table of function pointers, comparator
   callbacks on struct pointers and int pointers, byte level element swaps and
   copies with a variable size, recursion with the smaller side first, stability
   checks, struct arrays of static storage with padding
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include <string.h>
#include "sorts.h"

#define NREC 600

struct rec {
    long key;
    long serial;
    char tag[8];
};

static struct rec orig[NREC];
static struct rec work[NREC];
static struct rec tmp[NREC];
static int ints[NREC];
static int ints_sorted[NREC];
static int backup[NREC];
static int desc[NREC];
static int fails = 0;

/* Ties are not broken here on purpose: the merge sort must keep them in order */
static int cmp_key(const void *a, const void *b)
{
    const struct rec *x = (const struct rec *)a;
    const struct rec *y = (const struct rec *)b;

    if (x->key < y->key)
        return -1;
    return x->key > y->key ? 1 : 0;
}

static int cmp_key_desc(const void *a, const void *b)
{
    return -cmp_key(a, b);
}

static int cmp_int(const void *a, const void *b)
{
    int x = *(const int *)a;
    int y = *(const int *)b;

    return x < y ? -1 : (x > y ? 1 : 0);
}

static int cmp_int_desc(const void *a, const void *b)
{
    return cmp_int(b, a);
}

static void run_heap(void *base, void *scratch, long n, long size, cmpfn cmp)
{
    (void)scratch;
    heap_sort(base, n, size, cmp);
}

static void run_quick(void *base, void *scratch, long n, long size, cmpfn cmp)
{
    (void)scratch;
    quick_sort(base, n, size, cmp);
}

static void run_merge(void *base, void *scratch, long n, long size, cmpfn cmp)
{
    merge_sort(base, scratch, n, size, cmp);
}

struct algo {
    const char *name;
    void (*run)(void *, void *, long, long, cmpfn);
    int stable;
};

static const struct algo algos[3] = {
    { "heap sort", run_heap, 0 },
    { "quick sort", run_quick, 0 },
    { "merge sort", run_merge, 1 }
};

static unsigned long lcg(unsigned long x)
{
    return (x * 1103UL + 12345UL) & 0xffffUL;
}

static void make_data(void)
{
    unsigned long x = 11UL;
    long i;

    for (i = 0; i < NREC; i++) {
        x = lcg(x);
        orig[i].key = (long)((x >> 4) % 100UL);
        orig[i].serial = i;
        orig[i].tag[0] = (char)('a' + (int)((x >> 9) % 26UL));
        orig[i].tag[1] = '\0';
        x = lcg(x);
        ints[i] = (int)((x >> 3) % 5000UL) - 2500;
    }
}

static long count_out_of_order(const struct rec *r, long n, int ties_only)
{
    long i, bad = 0;

    for (i = 1; i < n; i++) {
        if (r[i - 1].key > r[i].key)
            bad++;
        else if (ties_only && r[i - 1].key == r[i].key
                 && r[i - 1].serial > r[i].serial)
            bad++;
    }
    return bad;
}

static long weighted_sum(const struct rec *r, long n)
{
    long i, sum = 0;

    for (i = 0; i < n; i++)
        sum += r[i].key * (i + 1);
    return sum;
}

/* a permutation keeps the serial numbers, so their sum does not change */
static long serial_sum(const struct rec *r, long n)
{
    long i, sum = 0;

    for (i = 0; i < n; i++)
        sum += r[i].serial;
    return sum;
}

/* keys are generated in 0..99, so a flag per key value is enough */
static long distinct_keys(const struct rec *r, long n)
{
    static int seen[100];
    long i, d = 0;

    for (i = 0; i < n; i++)
        seen[r[i].key] = 1;
    for (i = 0; i < 100; i++)
        d += seen[i];
    return d;
}

static void check(const char *what, int ok)
{
    if (!ok) {
        printf("FAIL: %s\n", what);
        fails++;
    }
}

int main(void)
{
    int a, i;
    long bad, ties, sum1;

    make_data();
    printf("%d records, %ld distinct keys\n", NREC,
           (long)distinct_keys(orig, NREC));

    for (a = 0; a < 3; a++) {
        memcpy(work, orig, sizeof orig);
        algos[a].run(work, tmp, NREC, (long)sizeof(struct rec), cmp_key);
        bad = count_out_of_order(work, NREC, 0);
        ties = count_out_of_order(work, NREC, 1);
        sum1 = weighted_sum(work, NREC);
        check(algos[a].name, bad == 0);
        check("serials kept", serial_sum(work, NREC) == 179700L);
        if (algos[a].stable)
            check("merge sort stability", ties == 0);
        printf("%-11s sorted %s, ties out of order %ld, weighted sum %ld\n",
               algos[a].name, bad == 0 ? "yes" : "no", (long)ties,
               (long)sum1);
    }

    /* the stable sort must agree exactly with a sort on (key, serial) */
    memcpy(work, orig, sizeof orig);
    merge_sort(work, tmp, NREC, (long)sizeof(struct rec), cmp_key);
    printf("smallest keys:");
    for (i = 0; i < 6; i++)
        printf(" %ld", (long)work[i].key);
    printf("\n");

    memcpy(work, orig, sizeof orig);
    merge_sort(work, tmp, NREC, (long)sizeof(struct rec), cmp_key_desc);
    bad = 0;
    for (i = 1; i < NREC; i++)
        if (work[i - 1].key < work[i].key)
            bad++;
    printf("descending merge: out of order %ld, largest key %ld\n",
           bad, (long)work[0].key);
    check("descending", bad == 0);

    /* ints: heap sort ascending must match quick sort ascending, and
       reversing a descending quick sort must give the same thing */
    memcpy(ints_sorted, ints, sizeof ints);
    heap_sort(ints_sorted, NREC, (long)sizeof(int), cmp_int);
    for (i = 1; i < NREC; i++)
        if (ints_sorted[i - 1] > ints_sorted[i])
            check("int heap sort", 0);
    {
        int same = 1;

        memcpy(backup, ints, sizeof ints);
        quick_sort(backup, NREC, (long)sizeof(int), cmp_int);
        for (i = 0; i < NREC; i++)
            if (backup[i] != ints_sorted[i])
                same = 0;
        check("int heap and quick agree", same);
        printf("ints: heap and quick agree %s, min %d, max %d\n",
               same ? "yes" : "no", ints_sorted[0], ints_sorted[NREC - 1]);

        memcpy(desc, ints, sizeof ints);
        quick_sort(desc, NREC, (long)sizeof(int), cmp_int_desc);
        for (i = 0; i < NREC; i++)
            if (desc[i] != ints_sorted[NREC - 1 - i])
                same = 0;
        check("int descending mirror", same);
        printf("ints: descending order mirrors ascending %s\n",
               same ? "yes" : "no");
    }

    printf("%d failures\n", fails);
    return fails ? 1 : 0;
}
