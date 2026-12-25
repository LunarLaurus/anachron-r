#include <stddef.h>
#include "arena.h"

void arena_init(struct arena *a, void *mem, long size, long count,
                long *stack, unsigned char *used)
{
    long i;

    a->base = (char *)mem;
    a->size = size;
    a->count = count;
    a->stack = stack;
    a->used = used;
    a->inuse = 0L;
    a->peak = 0L;
    /* pushed high to low, so block 0 is the first one handed out */
    for (i = 0; i < count; i++) {
        stack[i] = count - 1 - i;
        used[i] = 0;
    }
    a->top = count;
}

void *arena_alloc(struct arena *a)
{
    long idx;

    if (a->top == 0)
        return NULL;
    a->top--;
    idx = a->stack[a->top];
    a->used[idx] = 1;
    a->inuse++;
    if (a->inuse > a->peak)
        a->peak = a->inuse;
    return (void *)(a->base + idx * a->size);
}

/* Blocks are found by comparing addresses with the base of each block.
   Only equality is used, so a foreign pointer is simply not found. */
int arena_free(struct arena *a, void *p)
{
    char *cp = (char *)p;
    long i;

    for (i = 0; i < a->count; i++) {
        if (cp == a->base + i * a->size) {
            if (!a->used[i])
                return -1;
            a->used[i] = 0;
            a->stack[a->top] = i;
            a->top++;
            a->inuse--;
            return 0;
        }
    }
    return -1;
}
