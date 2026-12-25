#ifndef HASHTAB_H
#define HASHTAB_H

#define HT_KEYLEN 20        /* includes the terminating zero */
#define HT_BUCKETS 256      /* must be a power of two */
#define HT_NODES 1000

/* Nodes refer to each other by index, not by pointer, so the whole table
   is one plain block of static data that needs no allocator. */
struct ht_node {
    char key[HT_KEYLEN];
    long value;
    int next;               /* index of the next node in the chain, -1 at the end */
};

struct ht {
    int bucket[HT_BUCKETS];
    int freelist;
    long count;
    struct ht_node node[HT_NODES];
};

void ht_init(struct ht *h);
unsigned long ht_hash(const char *s);

/* Returns 0 on success, -1 if the key is too long or the table is full */
int ht_put(struct ht *h, const char *key, long value);

/* Returns 1 and sets *value when the key is present, 0 otherwise */
int ht_get(const struct ht *h, const char *key, long *value);

/* Returns 1 when the key was removed, 0 when it was not present */
int ht_del(struct ht *h, const char *key);

int ht_chain_len(const struct ht *h, int b);

#endif
