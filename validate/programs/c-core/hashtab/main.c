/* corpus: chained hash table with string keys, word counting and deletion
   exercises: index linked nodes in a static pool, free list reuse after
   delete, FNV-1a hashing with masks, comma expressions in for loops,
   strcmp and strcpy over fixed size key fields, counters kept in long
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include <string.h>
#include "hashtab.h"

#define NTOKENS 4000
#define NVOCAB 40
#define NKEYS 500

static struct ht table;
static long refcount[NVOCAB];
static char keybuf[HT_KEYLEN];
static int fails = 0;

static const char *vocab[NVOCAB] = {
    "the", "of", "and", "to", "in", "is", "that", "for", "it", "as",
    "was", "with", "be", "by", "on", "not", "he", "this", "are", "or",
    "his", "from", "at", "which", "but", "have", "an", "had", "they", "you",
    "were", "their", "one", "all", "we", "can", "her", "has", "there", "been"
};

static unsigned long lcg(unsigned long x)
{
    return (x * 1103UL + 12345UL) & 0xffffUL;
}

/* Multiplying two uniform draws gives a skew towards the early words */
static int pick_word(unsigned long *x)
{
    unsigned long a, b;

    *x = lcg(*x);
    a = (*x >> 4) % NVOCAB;
    *x = lcg(*x);
    b = (*x >> 4) % NVOCAB;
    return (int)((a * b) / NVOCAB);
}

static void expect(int ok, const char *what)
{
    if (!ok) {
        printf("FAIL: %s\n", what);
        fails++;
    }
}

static void count_words(void)
{
    unsigned long x = 17UL;
    int t, w;
    long v;

    for (t = 0; t < NTOKENS; t++) {
        w = pick_word(&x);
        refcount[w]++;
        v = 0L;
        ht_get(&table, vocab[w], &v);
        expect(ht_put(&table, vocab[w], v + 1L) == 0, "put word");
    }
}

static void check_words(void)
{
    int w, most = 0;
    long v, total = 0L;

    for (w = 0; w < NVOCAB; w++) {
        total += refcount[w];
        if (refcount[w] == 0)
            expect(ht_get(&table, vocab[w], &v) == 0, "unused word absent");
        else
            expect(ht_get(&table, vocab[w], &v) == 1 && v == refcount[w],
                   "word count");
        if (refcount[w] > refcount[most])
            most = w;
    }
    expect(total == NTOKENS, "token total");
    printf("text: %d tokens, %ld distinct words, most common \"%s\" (%ld times)\n",
           NTOKENS, table.count, vocab[most], refcount[most]);
}

static void chain_report(void)
{
    int b, longest = 0, empty = 0, len;

    for (b = 0; b < HT_BUCKETS; b++) {
        len = ht_chain_len(&table, b);
        if (len == 0)
            empty++;
        if (len > longest)
            longest = len;
    }
    printf("buckets: %d, empty %d, longest chain %d\n",
           HT_BUCKETS, empty, longest);
}

static void make_key(int i)
{
    sprintf(keybuf, "k%03d", i);
}

/* Keys k000 to k499 get value i*i mod 1000; every third one is deleted */
static void keys_round(void)
{
    int i, removed = 0, found_ok = 1;
    long v, sum = 0L;

    for (i = 0; i < NKEYS; i++) {
        make_key(i);
        expect(ht_put(&table, keybuf, (long)((i * i) % 1000)) == 0, "put key");
    }
    for (i = 0; i < NKEYS; i += 3) {
        make_key(i);
        if (ht_del(&table, keybuf))
            removed++;
    }
    expect(removed == 167, "removed count");
    for (i = 0; i < NKEYS; i++) {
        int present;

        make_key(i);
        present = ht_get(&table, keybuf, &v);
        if (i % 3 == 0) {
            if (present)
                found_ok = 0;
        } else {
            if (!present || v != (long)((i * i) % 1000))
                found_ok = 0;
            else
                sum += v;
        }
    }
    expect(found_ok, "lookups after delete");
    printf("keys: %d inserted, %d removed, %ld left, value sum %ld\n",
           NKEYS, removed, table.count, sum);

    make_key(0);
    printf("deleting an absent key returns %d\n", ht_del(&table, keybuf));
    expect(ht_del(&table, keybuf) == 0, "absent delete");

    /* the freed nodes are reused, so the pool never runs out */
    for (i = 0; i < NKEYS; i += 3) {
        make_key(i);
        expect(ht_put(&table, keybuf, 7L) == 0, "reinsert");
    }
    printf("after reinserting %d keys, %ld entries\n", removed, table.count);
}

static void long_key_check(void)
{
    char big[HT_KEYLEN + 4];
    int i;

    for (i = 0; i < HT_KEYLEN + 3; i++)
        big[i] = 'x';
    big[HT_KEYLEN + 3] = '\0';
    expect(ht_put(&table, big, 1L) == -1, "over long key rejected");
    printf("key of %d characters rejected: %s\n", (int)strlen(big),
           ht_put(&table, big, 1L) == -1 ? "yes" : "no");
}

int main(void)
{
    ht_init(&table);
    count_words();
    check_words();
    chain_report();
    keys_round();
    long_key_check();
    printf("hash of \"the\" is %08lx\n", ht_hash("the"));
    expect(ht_hash("") == 2166136261UL, "empty hash");
    printf("%d failures\n", fails);
    return fails ? 1 : 0;
}
