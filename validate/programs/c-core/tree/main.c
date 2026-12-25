/* corpus: AVL tree with insert and delete, checked against a plain reference table
   exercises: recursive functions that return a new subtree root, single and
   double rotations, deletion by copying the in order successor, index linked
   nodes in a static pool with a free list, deep recursion with small frames,
   in order walks into a caller buffer
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "avl.h"

#define KEYRANGE 500
#define NOPS 2000
#define NSORTED 300

static struct avl tree;
static struct avl seq;
static long refval[KEYRANGE];
static int refhas[KEYRANGE];
static long walked[AVL_MAX];
static int fails = 0;

static unsigned long lcg(unsigned long x)
{
    return (x * 1103UL + 12345UL) & 0xffffUL;
}

static void expect(int ok, const char *what)
{
    if (!ok) {
        printf("FAIL: %s\n", what);
        fails++;
    }
}

static long ref_count(void)
{
    long k, n = 0L;

    for (k = 0; k < KEYRANGE; k++)
        n += refhas[k];
    return n;
}

/* Compares the tree's in order walk with the reference, key by key */
static int walk_matches(void)
{
    long k, n = 0L;

    avl_walk(&tree, walked, (long)AVL_MAX);
    for (k = 0; k < KEYRANGE; k++) {
        if (refhas[k]) {
            if (n >= (long)AVL_MAX || walked[n] != k)
                return 0;
            n++;
        }
    }
    return n == ref_count();
}

static void run_ops(void)
{
    unsigned long x = 42UL;
    int op, kind, got, want, ins = 0, del = 0, fnd = 0;
    long key, v;

    for (op = 0; op < NOPS; op++) {
        x = lcg(x);
        key = (long)((x >> 4) % KEYRANGE);
        x = lcg(x);
        kind = (int)((x >> 4) % 10UL);
        if (kind < 4) {
            want = refhas[key] ? 0 : 1;
            got = avl_insert(&tree, key, (long)op);
            expect(got == want, "insert result");
            refhas[key] = 1;
            refval[key] = (long)op;
            ins++;
        } else if (kind < 7) {
            want = refhas[key];
            got = avl_delete(&tree, key);
            expect(got == want, "delete result");
            refhas[key] = 0;
            del++;
        } else {
            want = refhas[key];
            got = avl_find(&tree, key, &v);
            expect(got == want, "find result");
            if (want)
                expect(v == refval[key], "find value");
            fnd++;
        }
        if ((op + 1) % 250 == 0)
            expect(avl_check(&tree) && tree.count == ref_count(), "invariants");
    }
    printf("ops %d: %d inserts, %d deletes, %d lookups\n", NOPS, ins, del, fnd);
    printf("tree: %ld keys, height %d, valid %s, in order walk %s\n",
           tree.count, avl_height(&tree),
           avl_check(&tree) ? "yes" : "no",
           walk_matches() ? "matches" : "differs");
}

/* Ascending input is the worst case for a plain binary tree, and the
   AVL rule keeps the height near log2 of the count */
static void sorted_run(void)
{
    long i;
    int h;

    avl_init(&seq);
    for (i = 0; i < NSORTED; i++)
        expect(avl_insert(&seq, i, i * i) == 1, "sorted insert");
    h = avl_height(&seq);
    printf("sorted insert of %d keys gives height %d, valid %s\n",
           NSORTED, h, avl_check(&seq) ? "yes" : "no");
    expect(h <= 10, "sorted height bound");

    for (i = 1; i < NSORTED; i += 2)
        expect(avl_delete(&seq, i) == 1, "odd delete");
    printf("after deleting odd keys: %ld keys, height %d, valid %s\n",
           seq.count, avl_height(&seq), avl_check(&seq) ? "yes" : "no");
    expect(avl_check(&seq), "valid after deletes");
}

int main(void)
{
    avl_init(&tree);
    run_ops();
    sorted_run();
    printf("%d failures\n", fails);
    return fails ? 1 : 0;
}
