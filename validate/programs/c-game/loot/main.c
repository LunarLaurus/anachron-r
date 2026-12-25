/* corpus: seeded xorshift generator, dice distribution tables and weighted loot tables with sparse rarity switch
   exercises: sparse switch on long, cumulative weight search with early return, array
              folding in a nested loop, unsigned long masks, const struct tables
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "loot.h"

#define KILLS 3000
#define NLOOT 6

static const struct drop goblin[NLOOT] = {
    { 101, 30, 1L }, { 102, 25, 10L }, { 103, 20, 50L },
    { 104, 15, 1000L }, { 105, 8, 40000L }, { 106, 2, 1L }
};

static long ways[MAX_DICE_SUM + 1];
static int fails = 0;

static void expect(const char *what, long got, long want)
{
    if (got != want) {
        fails++;
    }
    printf("%-26s got %ld want %ld %s\n", what, got, want,
           (got == want) ? "ok" : "BAD");
}

static void expect_ul(const char *what, unsigned long got, unsigned long want)
{
    if (got != want) {
        fails++;
    }
    printf("%-26s got %lu want %lu %s\n", what, got, want,
           (got == want) ? "ok" : "BAD");
}

static void generator_tests(void)
{
    xs_seed(2463534242UL);
    expect_ul("xorshift first", xs_next(), 723471715UL);
    expect_ul("xorshift second", xs_next(), 2497366906UL);
    xs_seed(0UL);
    expect("zero seed replaced", (long)(xs_next() != 0UL), 1L);
}

static void dice_tests(void)
{
    long sum = 0L;
    int s;

    dice_ways(ways, 2, 6);
    expect("2d6 sum 2", ways[2], 1L);
    expect("2d6 sum 7", ways[7], 6L);
    expect("2d6 sum 12", ways[12], 1L);
    for (s = 0; s <= MAX_DICE_SUM; s++) {
        sum += ways[s];
    }
    expect("2d6 total outcomes", sum, 36L);
    dice_ways(ways, 3, 6);
    expect("3d6 sum 10", ways[10], 27L);
    dice_ways(ways, 2, 20);
    expect("2d20 sum 21", ways[21], 20L);
}

static void selection_tests(void)
{
    long hits[NLOOT];
    int roll, i, total;

    total = table_total(goblin, NLOOT);
    expect("table weights", (long)total, 100L);
    for (i = 0; i < NLOOT; i++) {
        hits[i] = 0L;
    }
    for (roll = 0; roll < total; roll++) {
        hits[pick(goblin, NLOOT, roll)]++;
    }
    for (i = 0; i < NLOOT; i++) {
        expect("rolls equal weight", hits[i], (long)goblin[i].weight);
    }
    expect("rarity 1000 bonus", rarity_bonus(1000L), 20L);
    expect("rarity 7 unknown", rarity_bonus(7L), -1L);
}

static void simulation(void)
{
    long counts[NLOOT], bonus = 0L, drops = 0L, unknown = 0L, dsum = 0L;
    int k, d, i, idx, ndrop, total;

    for (i = 0; i < NLOOT; i++) {
        counts[i] = 0L;
    }
    xs_seed(77UL);
    total = table_total(goblin, NLOOT);
    for (k = 0; k < KILLS; k++) {
        ndrop = dice_roll(1, 4);
        for (d = 0; d < ndrop; d++) {
            idx = pick(goblin, NLOOT, xs_range(total));
            counts[idx]++;
            drops++;
            if (rarity_bonus(goblin[idx].rarity) < 0L) {
                unknown++;
            } else {
                bonus += rarity_bonus(goblin[idx].rarity);
            }
        }
    }
    for (i = 0; i < NLOOT; i++) {
        printf("item %d: %ld\n", goblin[i].item, counts[i]);
        dsum += counts[i];
    }
    printf("drops %ld, bonus %ld\n", drops, bonus);
    expect("counts add up", dsum, drops);
    expect("unknown rarities", unknown, 0L);
    expect("drops within band", (long)(drops >= KILLS && drops <= 4L * KILLS), 1L);
    expect("common item most often", (long)(counts[0] > counts[4]), 1L);
}

int main(void)
{
    generator_tests();
    dice_tests();
    selection_tests();
    simulation();
    if (fails == 0) {
        printf("loot: all checks passed\n");
        return 0;
    }
    printf("loot: %d check(s) FAILED\n", fails);
    return 1;
}
