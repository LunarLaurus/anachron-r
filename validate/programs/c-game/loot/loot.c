#include "loot.h"

/* Marsaglia's xorshift32 (13, 17, 5). The masks keep every value in 32 bits,
   so the sequence is the same whether long is 32 or 64 bits wide. */
static unsigned long xs_state = 2463534242UL;

void xs_seed(unsigned long s)
{
    xs_state = (s == 0UL) ? 1UL : (s & 0xffffffffUL);
}

unsigned long xs_next(void)
{
    xs_state ^= (xs_state << 13) & 0xffffffffUL;
    xs_state ^= xs_state >> 17;
    xs_state ^= (xs_state << 5) & 0xffffffffUL;
    return xs_state;
}

int xs_range(int n)
{
    return (int)(xs_next() % (unsigned long)n);
}

/* Counts how many ways each total can come up. Each die is folded into the
   table in turn, so the work is count * sides * MAX_DICE_SUM. */
void dice_ways(long *ways, int count, int sides)
{
    long tmp[MAX_DICE_SUM + 1];
    int d, s, f, top = 0;

    for (s = 0; s <= MAX_DICE_SUM; s++) {
        ways[s] = 0L;
    }
    ways[0] = 1L;
    for (d = 0; d < count; d++) {
        for (s = 0; s <= MAX_DICE_SUM; s++) {
            tmp[s] = 0L;
        }
        for (s = 0; s <= top; s++) {
            for (f = 1; f <= sides; f++) {
                tmp[s + f] += ways[s];
            }
        }
        top += sides;
        for (s = 0; s <= MAX_DICE_SUM; s++) {
            ways[s] = tmp[s];
        }
    }
}

int dice_roll(int count, int sides)
{
    int i, total = 0;

    for (i = 0; i < count; i++) {
        total += xs_range(sides) + 1;
    }
    return total;
}

int table_total(const struct drop *tab, int n)
{
    int i, total = 0;

    for (i = 0; i < n; i++) {
        total += tab[i].weight;
    }
    return total;
}

/* Walks the cumulative weights. A roll from 0 to total-1 always lands on
   exactly one entry, so each entry gets as many rolls as its weight. */
int pick(const struct drop *tab, int n, int roll)
{
    int i, acc = 0;

    for (i = 0; i < n; i++) {
        acc += tab[i].weight;
        if (roll < acc) {
            return i;
        }
    }
    return n - 1;
}

/* Sparse rarity codes, so the compiler has to use a compare tree rather
   than a jump table. Unknown codes return -1. */
long rarity_bonus(long rarity)
{
    switch (rarity) {
    case 1L:
        return 0L;
    case 10L:
        return 2L;
    case 50L:
        return 5L;
    case 1000L:
        return 20L;
    case 40000L:
        return 80L;
    default:
        return -1L;
    }
}
