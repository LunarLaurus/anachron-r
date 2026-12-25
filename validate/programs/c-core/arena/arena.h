#ifndef ARENA_H
#define ARENA_H

/* Fixed size block allocator over storage the caller owns, typically a
   static array of one struct type. Blocks are handed out and taken back
   in constant time through a stack of free indices. */

struct arena {
    char *base;             /* first block */
    long size;              /* bytes per block */
    long count;             /* number of blocks */
    long top;               /* entries in use of stack */
    long *stack;            /* indices of free blocks */
    unsigned char *used;    /* one flag per block, 1 while allocated */
    long inuse;
    long peak;
};

/* mem must be an array of count objects of the block type, size must be
   sizeof that type, and stack and used must each hold count entries. */
void arena_init(struct arena *a, void *mem, long size, long count,
                long *stack, unsigned char *used);

/* Returns a block, or NULL when the arena is exhausted */
void *arena_alloc(struct arena *a);

/* Returns 0 on success, -1 for a pointer that is not a block of this
   arena or a block that is already free */
int arena_free(struct arena *a, void *p);

#endif
