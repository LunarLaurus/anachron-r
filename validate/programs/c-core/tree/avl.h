#ifndef AVL_H
#define AVL_H

#define AVL_NIL (-1)
#define AVL_MAX 600

struct avl_node {
    long key;
    long value;
    int left;
    int right;
    int height;         /* height of the subtree rooted here, leaf is 1 */
};

struct avl {
    int root;
    int freelist;       /* free nodes are chained through their left field */
    long count;
    struct avl_node node[AVL_MAX];
};

void avl_init(struct avl *t);

/* Returns 1 for a new key, 0 when an existing value was replaced,
   -1 when the pool is full. */
int avl_insert(struct avl *t, long key, long value);

/* Returns 1 when the key was removed, 0 when it was absent */
int avl_delete(struct avl *t, long key);

/* Returns 1 and sets *value when the key is present */
int avl_find(const struct avl *t, long key, long *value);

/* Returns 1 when the tree is ordered, balanced and every stored height is right */
int avl_check(const struct avl *t);

/* Writes the keys in ascending order and returns how many were written */
long avl_walk(const struct avl *t, long *keys, long max);

int avl_height(const struct avl *t);

#endif
