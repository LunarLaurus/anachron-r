/* corpus: fixed block allocator over static storage, with goto based rollback
   exercises: goto to a shared cleanup label on partial failure, struct pointers
   into a static array, pointer to pointer list unlinking, equality tests of
   pointers into one array, free stack reuse, byte blocks with explicit fill
   and check loops, counters that track peak use
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "arena.h"

#define NODES 200
#define BLOBS 100
#define BLOBBYTES 32

struct node {
    long key;
    struct node *next;
};

struct blob {
    unsigned char data[BLOBBYTES];
};

static struct node node_pool[NODES];
static long node_stack[NODES];
static unsigned char node_used[NODES];
static struct arena nodes;

static struct blob blob_pool[BLOBS];
static long blob_stack[BLOBS];
static unsigned char blob_used[BLOBS];
static struct arena blobs;

static int fails = 0;

static void expect(int ok, const char *what)
{
    if (!ok) {
        printf("FAIL: %s\n", what);
        fails++;
    }
}

/* Allocates count nodes onto *head. On a shortage everything taken so far
   goes back to the arena and the list is left as it was. */
static int build_list(struct arena *a, struct node **head, long count)
{
    struct node *n, *h = NULL;
    long i;

    for (i = 0; i < count; i++) {
        n = (struct node *)arena_alloc(a);
        if (n == NULL)
            goto fail;
        n->key = i + 1;
        n->next = h;
        h = n;
    }
    *head = h;
    return 0;

fail:
    while (h != NULL) {
        struct node *nx = h->next;

        arena_free(a, h);
        h = nx;
    }
    return -1;
}

static long list_sum(const struct node *h)
{
    long sum = 0L;

    for (; h != NULL; h = h->next)
        sum += h->key;
    return sum;
}

/* Frees every node whose key is even, relinking the rest in order.
   The pointer to pointer walk avoids a special case for the head. */
static long unlink_even(struct arena *a, struct node **head)
{
    struct node **pp = head;
    struct node *victim;
    long freed = 0L;

    while (*pp != NULL) {
        if ((*pp)->key % 2 == 0) {
            victim = *pp;
            *pp = victim->next;
            arena_free(a, victim);
            freed++;
        } else {
            pp = &(*pp)->next;
        }
    }
    return freed;
}

static void free_all(struct arena *a, struct node **head)
{
    struct node *h = *head;

    while (h != NULL) {
        struct node *nx = h->next;

        arena_free(a, h);
        h = nx;
    }
    *head = NULL;
}

static void blob_fill(struct blob *b, int seed)
{
    int i;

    for (i = 0; i < BLOBBYTES; i++)
        b->data[i] = (unsigned char)((seed * 37 + i * 11) & 0xff);
}

static int blob_ok(const struct blob *b, int seed)
{
    int i;

    for (i = 0; i < BLOBBYTES; i++) {
        if (b->data[i] != (unsigned char)((seed * 37 + i * 11) & 0xff))
            return 0;
    }
    return 1;
}

static void node_checks(void)
{
    struct node *list = NULL, *extra = NULL, *keep = NULL;
    struct node local;
    long freed;
    int rc;

    rc = build_list(&nodes, &list, 150L);
    expect(rc == 0, "build 150 nodes");
    printf("built 150 nodes: key sum %ld, in use %ld, peak %ld\n",
           list_sum(list), nodes.inuse, nodes.peak);
    expect(list_sum(list) == 11325L, "key sum of 1 to 150");

    /* asking for 250 runs out after 50, and the 50 must come back */
    rc = build_list(&nodes, &extra, 250L);
    printf("build of 250 nodes failed: %s, in use after rollback %ld, peak %ld\n",
           rc != 0 ? "yes" : "no", nodes.inuse, nodes.peak);
    expect(rc == -1 && nodes.inuse == 150L, "rollback restores the arena");

    /* the head has key 150, which is even, so it is freed below and
       keep then refers to a block that is already free */
    keep = list;
    freed = unlink_even(&nodes, &list);
    printf("freed %ld even nodes, in use %ld, remaining key sum %ld\n",
           freed, nodes.inuse, list_sum(list));
    expect(freed == 75L && nodes.inuse == 75L, "unlink even keys");

    printf("second free of a block rejected: %s\n",
           arena_free(&nodes, keep) == -1 ? "yes" : "no");
    expect(arena_free(&nodes, keep) == -1, "double free");
    printf("free of a local variable rejected: %s\n",
           arena_free(&nodes, &local) == -1 ? "yes" : "no");
    expect(arena_free(&nodes, &local) == -1, "foreign free");

    rc = build_list(&nodes, &extra, 50L);
    expect(rc == 0 && nodes.inuse == 125L, "reuse freed blocks");
    printf("reused 50 blocks, in use %ld\n", nodes.inuse);
    free_all(&nodes, &extra);
    free_all(&nodes, &list);
    printf("all nodes returned, in use %ld\n", nodes.inuse);
    expect(nodes.inuse == 0L, "nodes empty");
}

static void blob_checks(void)
{
    struct blob *got[BLOBS];
    int i, ok = 1;

    for (i = 0; i < BLOBS; i++) {
        got[i] = (struct blob *)arena_alloc(&blobs);
        if (got[i] == NULL) {
            ok = 0;
            break;
        }
        blob_fill(got[i], i);
    }
    expect(ok && arena_alloc(&blobs) == NULL, "blob arena exhausted exactly");
    for (i = 0; i < BLOBS && ok; i++) {
        if (!blob_ok(got[i], i))
            ok = 0;
    }
    expect(ok, "blob contents intact");
    printf("%d blobs of %d bytes filled and checked: %s, peak %ld\n",
           BLOBS, BLOBBYTES, ok ? "yes" : "no", blobs.peak);
    for (i = 0; i < BLOBS; i++)
        arena_free(&blobs, got[i]);
    printf("blobs returned, in use %ld\n", blobs.inuse);
    expect(blobs.inuse == 0L, "blobs empty");
}

int main(void)
{
    arena_init(&nodes, node_pool, (long)sizeof(struct node), NODES,
               node_stack, node_used);
    arena_init(&blobs, blob_pool, (long)sizeof(struct blob), BLOBS,
               blob_stack, blob_used);
    node_checks();
    blob_checks();
    printf("%d failures\n", fails);
    return fails ? 1 : 0;
}
