#include "avl.h"

void avl_init(struct avl *t)
{
    int i;

    for (i = 0; i < AVL_MAX; i++)
        t->node[i].left = (i + 1 < AVL_MAX) ? i + 1 : AVL_NIL;
    t->freelist = 0;
    t->root = AVL_NIL;
    t->count = 0L;
}

static int hgt(const struct avl *t, int n)
{
    return n == AVL_NIL ? 0 : t->node[n].height;
}

static void update(struct avl *t, int n)
{
    int hl = hgt(t, t->node[n].left);
    int hr = hgt(t, t->node[n].right);

    t->node[n].height = (hl > hr ? hl : hr) + 1;
}

/* Single rotations. The new subtree root is returned to the caller. */
static int rot_right(struct avl *t, int y)
{
    int x = t->node[y].left;

    t->node[y].left = t->node[x].right;
    t->node[x].right = y;
    update(t, y);
    update(t, x);
    return x;
}

static int rot_left(struct avl *t, int x)
{
    int y = t->node[x].right;

    t->node[x].right = t->node[y].left;
    t->node[y].left = x;
    update(t, x);
    update(t, y);
    return y;
}

/* Restores the AVL rule at n. A double rotation is used when the heavy
   child leans the other way, which is the "zig zag" case. */
static int rebalance(struct avl *t, int n)
{
    int bal, l, r;

    update(t, n);
    l = t->node[n].left;
    r = t->node[n].right;
    bal = hgt(t, l) - hgt(t, r);
    if (bal > 1) {
        if (hgt(t, t->node[l].left) < hgt(t, t->node[l].right))
            t->node[n].left = rot_left(t, l);
        return rot_right(t, n);
    }
    if (bal < -1) {
        if (hgt(t, t->node[r].right) < hgt(t, t->node[r].left))
            t->node[n].right = rot_right(t, r);
        return rot_left(t, n);
    }
    return n;
}

static int find_node(const struct avl *t, long key)
{
    int n = t->root;

    while (n != AVL_NIL) {
        if (key < t->node[n].key)
            n = t->node[n].left;
        else if (key > t->node[n].key)
            n = t->node[n].right;
        else
            return n;
    }
    return AVL_NIL;
}

static int insert_rec(struct avl *t, int n, long key, long value, int *status)
{
    int m;

    if (n == AVL_NIL) {
        m = t->freelist;
        t->freelist = t->node[m].left;
        t->node[m].key = key;
        t->node[m].value = value;
        t->node[m].left = AVL_NIL;
        t->node[m].right = AVL_NIL;
        t->node[m].height = 1;
        *status = 1;
        return m;
    }
    if (key < t->node[n].key) {
        t->node[n].left = insert_rec(t, t->node[n].left, key, value, status);
    } else if (key > t->node[n].key) {
        t->node[n].right = insert_rec(t, t->node[n].right, key, value, status);
    } else {
        t->node[n].value = value;
        *status = 0;
        return n;
    }
    return rebalance(t, n);
}

int avl_insert(struct avl *t, long key, long value)
{
    int status = 0;

    /* check space first, so a failed insert never leaves a half linked node */
    if (t->freelist == AVL_NIL && find_node(t, key) == AVL_NIL)
        return -1;
    t->root = insert_rec(t, t->root, key, value, &status);
    if (status == 1)
        t->count++;
    return status;
}

/* Removes the minimum of a subtree and returns the new subtree root.
   The removed index is stored in *out. */
static int take_min(struct avl *t, int n, int *out)
{
    if (t->node[n].left == AVL_NIL) {
        *out = n;
        return t->node[n].right;
    }
    t->node[n].left = take_min(t, t->node[n].left, out);
    return rebalance(t, n);
}

static int delete_rec(struct avl *t, int n, long key, int *status)
{
    int child, succ;

    if (n == AVL_NIL)
        return AVL_NIL;
    if (key < t->node[n].key) {
        t->node[n].left = delete_rec(t, t->node[n].left, key, status);
    } else if (key > t->node[n].key) {
        t->node[n].right = delete_rec(t, t->node[n].right, key, status);
    } else {
        *status = 1;
        if (t->node[n].left == AVL_NIL || t->node[n].right == AVL_NIL) {
            child = t->node[n].left != AVL_NIL ? t->node[n].left : t->node[n].right;
            t->node[n].left = t->freelist;
            t->freelist = n;
            return child;
        }
        /* two children: the in order successor takes this node's place */
        t->node[n].right = take_min(t, t->node[n].right, &succ);
        t->node[succ].left = t->node[n].left;
        t->node[succ].right = t->node[n].right;
        t->node[n].left = t->freelist;
        t->freelist = n;
        return rebalance(t, succ);
    }
    return rebalance(t, n);
}

int avl_delete(struct avl *t, long key)
{
    int status = 0;

    t->root = delete_rec(t, t->root, key, &status);
    if (status == 1)
        t->count--;
    return status;
}

int avl_find(const struct avl *t, long key, long *value)
{
    int n = find_node(t, key);

    if (n == AVL_NIL)
        return 0;
    *value = t->node[n].value;
    return 1;
}

static int check_rec(const struct avl *t, int n)
{
    int hl, hr;

    if (n == AVL_NIL)
        return 0;
    hl = check_rec(t, t->node[n].left);
    if (hl < 0)
        return -1;
    hr = check_rec(t, t->node[n].right);
    if (hr < 0)
        return -1;
    if (hl - hr > 1 || hr - hl > 1)
        return -1;
    if (t->node[n].height != (hl > hr ? hl : hr) + 1)
        return -1;
    return t->node[n].height;
}

int avl_check(const struct avl *t)
{
    return check_rec(t, t->root) >= 0;
}

int avl_height(const struct avl *t)
{
    return hgt(t, t->root);
}

static long walk_rec(const struct avl *t, int n, long *keys, long max, long k)
{
    if (n == AVL_NIL)
        return k;
    k = walk_rec(t, t->node[n].left, keys, max, k);
    if (k < max)
        keys[k] = t->node[n].key;
    return walk_rec(t, t->node[n].right, keys, max, k + 1);
}

long avl_walk(const struct avl *t, long *keys, long max)
{
    return walk_rec(t, t->root, keys, max, 0L);
}
