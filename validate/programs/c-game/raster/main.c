/* corpus: polygon scan-line rasteriser with float edge setup, checked pixel by pixel against an even-odd reference
   exercises: float arithmetic in a scan-line loop, insertion sort of crossings,
              const struct pointers into arrays, a block-scope declaration, integer
              ceiling from float, per-row span loops, struct arrays on the stack
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "raster.h"

#define NRAND 40

static unsigned char fa[FW * FH];
static unsigned char fb[FW * FH];
static int fails = 0;
static unsigned long rng_state = 4242UL;

static long next_rand(long span)
{
    rng_state = (rng_state * 1103515245UL + 12345UL) & 0xffffffffUL;
    return (long)((rng_state >> 16) % (unsigned long)span);
}

static void expect(const char *what, long got, long want)
{
    if (got != want) {
        fails++;
    }
    printf("%-26s got %ld want %ld %s\n", what, got, want,
           (got == want) ? "ok" : "BAD");
}

static long count_colour(const unsigned char *f, unsigned char c)
{
    long n = 0L;
    int i;

    for (i = 0; i < FW * FH; i++) {
        if (f[i] == c) {
            n++;
        }
    }
    return n;
}

/* Fills the polygon both ways and returns the number of pixels that disagree. */
static long compare_fill(const struct point *pts, int n, unsigned char colour)
{
    long bad = 0L;
    int x, y;

    for (y = 0; y < FH * FW; y++) {
        fa[y] = 0;
        fb[y] = 0;
    }
    raster_fill(fa, pts, n, colour);
    for (y = 0; y < FH; y++) {
        for (x = 0; x < FW; x++) {
            if (inside_ref(pts, n, x, y)) {
                fb[y * FW + x] = colour;
            }
        }
    }
    for (y = 0; y < FW * FH; y++) {
        if (fa[y] != fb[y]) {
            bad++;
        }
    }
    return bad;
}

static void named_shapes(void)
{
    static const struct point rect[4] = { {2, 2}, {10, 2}, {10, 8}, {2, 8} };
    static const struct point tri[3] = { {20, 0}, {30, 0}, {20, 10} };
    static const struct point diamond[4] = { {40, 20}, {56, 28}, {40, 36}, {24, 28} };
    static const struct point arrow[5] = { {2, 20}, {20, 20}, {10, 24}, {20, 28}, {2, 28} };
    long bad = 0L;

    bad += compare_fill(rect, 4, 1);
    expect("rectangle pixels", count_colour(fa, 1), 48L);
    bad += compare_fill(tri, 3, 2);
    expect("triangle pixels", count_colour(fa, 2), 45L);
    bad += compare_fill(diamond, 4, 3);
    expect("diamond area", count_colour(fa, 3), 256L);
    bad += compare_fill(arrow, 5, 4);
    expect("arrowhead area", count_colour(fa, 4), 104L);
    expect("named shapes agree", bad, 0L);
}

static void random_shapes(void)
{
    struct point p[6];
    long total = 0L, bad = 0L, mism;
    int t, k, n;

    for (t = 0; t < NRAND; t++) {
        n = 3 + (int)next_rand(4L);
        for (k = 0; k < n; k++) {
            p[k].x = (int)next_rand(FW);
            p[k].y = (int)next_rand(FH);
        }
        mism = compare_fill(p, n, 5);
        if (mism != 0L) {
            bad++;
        }
        total += count_colour(fa, 5);
    }
    printf("random polygons %d, filled pixels %ld\n", NRAND, total);
    expect("random polygons agree", bad, 0L);
}

int main(void)
{
    named_shapes();
    random_shapes();
    if (fails == 0) {
        printf("raster: all checks passed\n");
        return 0;
    }
    printf("raster: %d check(s) FAILED\n", fails);
    return 1;
}
