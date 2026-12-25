#include <string.h>
#include "hashtab.h"

/* FNV-1a. The multiply is done in unsigned long and masked to 32 bits,
   so the value is the same whatever the width of long is. */
unsigned long ht_hash(const char *s)
{
    unsigned long h = 2166136261UL;

    for (; *s != '\0'; s++) {
        h ^= (unsigned long)(unsigned char)*s;
        h = (h * 16777619UL) & 0xffffffffUL;
    }
    return h;
}

static int bucket_of(const char *key)
{
    return (int)(ht_hash(key) & (HT_BUCKETS - 1));
}

void ht_init(struct ht *h)
{
    int i;

    for (i = 0; i < HT_BUCKETS; i++)
        h->bucket[i] = -1;
    for (i = 0; i < HT_NODES; i++) {
        h->node[i].key[0] = '\0';
        h->node[i].value = 0L;
        h->node[i].next = (i + 1 < HT_NODES) ? i + 1 : -1;
    }
    h->freelist = 0;
    h->count = 0L;
}

/* Finds the node for key in its chain. Returns the index or -1. */
static int find(const struct ht *h, const char *key)
{
    int n;

    for (n = h->bucket[bucket_of(key)]; n >= 0; n = h->node[n].next) {
        if (strcmp(h->node[n].key, key) == 0)
            return n;
    }
    return -1;
}

int ht_put(struct ht *h, const char *key, long value)
{
    int b, n;

    if (strlen(key) >= HT_KEYLEN)
        return -1;
    n = find(h, key);
    if (n >= 0) {
        h->node[n].value = value;
        return 0;
    }
    if (h->freelist < 0)
        return -1;
    n = h->freelist;
    h->freelist = h->node[n].next;
    b = bucket_of(key);
    strcpy(h->node[n].key, key);
    h->node[n].value = value;
    h->node[n].next = h->bucket[b];   /* new entries go to the front of the chain */
    h->bucket[b] = n;
    h->count++;
    return 0;
}

int ht_get(const struct ht *h, const char *key, long *value)
{
    int n = find(h, key);

    if (n < 0)
        return 0;
    *value = h->node[n].value;
    return 1;
}

int ht_del(struct ht *h, const char *key)
{
    int b = bucket_of(key);
    int n, prev = -1;

    for (n = h->bucket[b]; n >= 0; prev = n, n = h->node[n].next) {
        if (strcmp(h->node[n].key, key) != 0)
            continue;
        if (prev < 0)
            h->bucket[b] = h->node[n].next;
        else
            h->node[prev].next = h->node[n].next;
        h->node[n].next = h->freelist;   /* the node goes back on the free list */
        h->freelist = n;
        h->count--;
        return 1;
    }
    return 0;
}

int ht_chain_len(const struct ht *h, int b)
{
    int n, len = 0;

    for (n = h->bucket[b]; n >= 0; n = h->node[n].next)
        len++;
    return len;
}
