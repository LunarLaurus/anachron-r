/* corpus: ant colony grid simulation with scent diffusion, food piles and a state machine per ant
   exercises: nested loops over a 2-D grid, switch on enum, roulette selection with
              running subtraction, byte arithmetic with saturation, struct arrays in a
              static world, arrays of small constant tables indexed by loop variable
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "colony.h"

static struct world w;
static unsigned char a[GW * GH];
static unsigned char b[GW * GH];
static int fails = 0;

static void expect(const char *what, long got, long want)
{
    if (got != want) {
        fails++;
    }
    printf("%-24s got %ld want %ld %s\n", what, got, want,
           (got == want) ? "ok" : "BAD");
}

/* Hand values: a spike of 80 gives 40 at the centre and 10 at each of its
   four neighbours, since each neighbour sees the spike once in its sum. */
static void diffuse_tests(void)
{
    int i, bad = 0;

    for (i = 0; i < GW * GH; i++) {
        a[i] = 0;
    }
    a[10 * GW + 10] = 80;
    diffuse(b, a);
    expect("spike centre", (long)b[10 * GW + 10], 40L);
    expect("spike east", (long)b[10 * GW + 11], 10L);
    expect("spike west", (long)b[10 * GW + 9], 10L);
    expect("spike north", (long)b[9 * GW + 10], 10L);
    expect("spike south", (long)b[11 * GW + 10], 10L);
    expect("spike diagonal", (long)b[11 * GW + 11], 0L);
    for (i = 0; i < GW * GH; i++) {
        a[i] = 100;
    }
    diffuse(b, a);
    for (i = 0; i < GW * GH; i++) {
        if (b[i] != 100) {
            bad++;
        }
    }
    expect("flat field stays flat", (long)bad, 0L);
}

static int ants_in_grid(void)
{
    int i, n = 0;

    for (i = 0; i < NANTS; i++) {
        if (w.ants[i].x < 0 || w.ants[i].y < 0 || w.ants[i].x >= GW || w.ants[i].y >= GH) {
            n++;
        }
    }
    return n;
}

static void run_tests(void)
{
    long food0, bad_books = 0L, bad_grid = 0L;
    int t;

    world_init(&w, 424242UL);
    food0 = food_total(w.food);
    expect("initial food units", food0, 275L);
    for (t = 0; t < 2000; t++) {
        world_step(&w);
        if (food_total(w.food) + carried_total(&w) + w.delivered != food0) {
            bad_books++;
        }
        if (w.picked != carried_total(&w) + w.delivered) {
            bad_books++;
        }
        bad_grid += ants_in_grid();
    }
    expect("bookkeeping errors", bad_books, 0L);
    expect("ants off grid", bad_grid, 0L);
    expect("food was delivered", (w.delivered > 0L) ? 1L : 0L, 1L);
    printf("after 2000 ticks: picked %ld, delivered %ld, carrying %ld, food left %ld\n",
           w.picked, w.delivered, carried_total(&w), food_total(w.food));
    printf("scent hash %lu, food hash %lu\n",
           grid_hash(w.scent, GW * GH), grid_hash(w.food, GW * GH));
}

int main(void)
{
    diffuse_tests();
    run_tests();
    if (fails == 0) {
        printf("colony: all checks passed\n");
        return 0;
    }
    printf("colony: %d check(s) FAILED\n", fails);
    return 1;
}
