/* corpus: palette fading through a lookup table, nearest-colour search and 5-5-5 packing
   exercises: byte tables indexed by two subscripts, function pointers as arguments,
              struct returns by value, bit-field struct return, unsigned long packing
              with shifts, early returns from a search loop, multi-level loop nest
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "pal.h"

#define NPAL 16
#define NQ 300

static const struct rgb base[NPAL] = {
    {0, 0, 0}, {255, 255, 255}, {255, 0, 0}, {0, 255, 0},
    {0, 0, 255}, {255, 255, 0}, {0, 255, 255}, {255, 0, 255},
    {128, 128, 128}, {128, 0, 0}, {255, 128, 0}, {128, 64, 0},
    {224, 200, 160}, {0, 0, 128}, {128, 128, 0}, {192, 192, 192}
};

static struct rgb faded[NPAL];
static int fails = 0;
static unsigned long rng_state = 77UL;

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
    printf("%-22s got %ld want %ld %s\n", what, got, want,
           (got == want) ? "ok" : "BAD");
}

static unsigned long palette_checksum(const struct rgb *p, int n)
{
    unsigned long h;
    int i;

    h = 0UL;
    for (i = 0; i < n; i++) {
        h = (h * 33UL + (unsigned long)p[i].r) & 0xffffffffUL;
        h = (h * 33UL + (unsigned long)p[i].g) & 0xffffffffUL;
        h = (h * 33UL + (unsigned long)p[i].b) & 0xffffffffUL;
    }
    return h;
}

static void fade_tests(void)
{
    struct rgb a, b;
    int lvl;

    a.r = 200;
    a.g = 100;
    a.b = 50;
    b.r = fade_value(a.r, 8);
    b.g = fade_value(a.g, 8);
    b.b = fade_value(a.b, 8);
    expect("fade 200 at 8/16", b.r, 100L);
    expect("fade 100 at 8/16", b.g, 50L);
    expect("fade 50 at 8/16", b.b, 25L);
    expect("fade 255 at 16/16", fade_value(255, 16), 255L);
    expect("fade 255 at 0/16", fade_value(255, 0), 0L);
    for (lvl = 16; lvl >= 0; lvl -= 4) {
        fade_palette(base, faded, NPAL, lvl);
        printf("level %2d palette checksum %lu\n", lvl,
               palette_checksum(faded, NPAL));
    }
    fade_palette(base, faded, NPAL, 0);
    expect("black checksum", (long)palette_checksum(faded, NPAL), 0L);
}

static void nearest_tests(void)
{
    static const struct {
        struct rgb q;
        int want_idx;
        long want_d;
    } cases[] = {
        {{250, 10, 5}, 2, 150L},
        {{10, 10, 10}, 0, 300L},
        {{120, 120, 120}, 8, 192L},
        {{255, 128, 0}, 10, 0L},
        {{200, 190, 150}, 12, 776L},
        {{64, 0, 0}, 0, 4096L},
        {{64, 64, 64}, 11, 8192L}
    };
    int i, idx;
    long d;

    for (i = 0; i < (int)(sizeof(cases) / sizeof(cases[0])); i++) {
        idx = nearest(base, NPAL, cases[i].q, dist_sq, &d);
        printf("query %d nearest %d dist %ld\n", i, idx, d);
        if (idx != cases[i].want_idx || d != cases[i].want_d) {
            fails++;
        }
    }
    idx = nearest(base, NPAL, cases[0].q, dist_manhattan, &d);
    expect("manhattan red", (long)idx, 2L);
    expect("manhattan dist", d, 20L);
}

static void random_tests(void)
{
    int i, j, idx, bad = 0;
    long d, brute, bd;
    struct rgb q;

    for (i = 0; i < NQ; i++) {
        q.r = (unsigned char)next_rand(256L);
        q.g = (unsigned char)next_rand(256L);
        q.b = (unsigned char)next_rand(256L);
        idx = nearest(base, NPAL, q, dist_sq, &d);
        bd = dist_sq(base[0], q);
        for (j = 1; j < NPAL; j++) {
            brute = dist_sq(base[j], q);
            if (brute < bd) {
                bd = brute;
            }
        }
        if (d != bd || dist_sq(base[idx], q) != d) {
            bad++;
        }
    }
    printf("random queries %d, mismatches %d\n", NQ, bad);
    expect("random mismatches", (long)bad, 0L);
}

static void packing_tests(void)
{
    struct rgb c;
    struct c555 p;

    c.r = 0x12;
    c.g = 0x34;
    c.b = 0x56;
    expect("pack 12 34 56", (long)pack_rgb(c), 0x123456L);
    c.r = 255;
    c.g = 128;
    c.b = 0;
    p = to_555(c);
    printf("555 of (255,128,0): r=%u g=%u b=%u\n",
           (unsigned int)p.r, (unsigned int)p.g, (unsigned int)p.b);
    expect("555 red field", (long)p.r, 31L);
    expect("555 green field", (long)p.g, 16L);
    expect("555 blue field", (long)p.b, 0L);
}

int main(void)
{
    fade_build();
    fade_tests();
    nearest_tests();
    random_tests();
    packing_tests();
    if (fails == 0) {
        printf("palette: all checks passed\n");
        return 0;
    }
    printf("palette: %d check(s) FAILED\n", fails);
    return 1;
}
