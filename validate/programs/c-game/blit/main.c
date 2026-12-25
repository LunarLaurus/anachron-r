/* corpus: sprite blitter with transparency, flip and screen clipping into a byte buffer
   exercises: nested loops over 2-D arrays, struct pointers passed to functions,
              long multiply for buffer offsets, wrapped 32-bit checksum loop,
              conditional stores in an inner loop, unsigned char arithmetic
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "blit.h"

#define NRAND 400

static unsigned char screen[SCR_W * SCR_H];
static unsigned char refscr[SCR_W * SCR_H];
static unsigned char ring_pix[64];
static unsigned char check_pix[30];
static unsigned char solid_pix[16];
static struct sprite spr[3];
static int fails = 0;
static unsigned long rng_state = 2024UL;

/* Same generator as the other programs in this set, so results are repeatable. */
static long next_rand(long span)
{
    rng_state = (rng_state * 1103515245UL + 12345UL) & 0xffffffffUL;
    return (long)((rng_state >> 16) % (unsigned long)span);
}

static void build_sprites(void)
{
    int x, y, dx, dy, d2;

    for (y = 0; y < 8; y++) {
        for (x = 0; x < 8; x++) {
            dx = x - 3;
            dy = y - 3;
            d2 = dx * dx + dy * dy;
            ring_pix[y * 8 + x] = (d2 <= 10) ? (unsigned char)((x * 3 + y * 5) % 7 + 1) : 0;
        }
    }
    for (y = 0; y < 5; y++) {
        for (x = 0; x < 6; x++) {
            check_pix[y * 6 + x] = ((x + y) & 1)
                ? (unsigned char)((x * 40 + y * 7 + 1) % 251 + 1) : 0;
        }
    }
    for (y = 0; y < 4; y++) {
        for (x = 0; x < 4; x++) {
            solid_pix[y * 4 + x] = (unsigned char)(200 + (x ^ y));
        }
    }
    spr[0].w = 8;
    spr[0].h = 8;
    spr[0].pix = ring_pix;
    spr[1].w = 6;
    spr[1].h = 5;
    spr[1].pix = check_pix;
    spr[2].w = 4;
    spr[2].h = 4;
    spr[2].pix = solid_pix;
}

/* Straight per-pixel reference, with bounds tested for every pixel. */
static void ref_blit(const struct sprite *sp, int x, int y, int flip, struct blit_stats *st)
{
    int i, j, sx, dx, dy;
    unsigned char c;

    for (j = 0; j < sp->h; j++) {
        for (i = 0; i < sp->w; i++) {
            sx = flip ? sp->w - 1 - i : i;
            c = sp->pix[j * sp->w + sx];
            dx = x + i;
            dy = y + j;
            if (dx < 0 || dy < 0 || dx >= SCR_W || dy >= SCR_H) {
                st->clipped++;
            } else if (c != 0) {
                refscr[dy * SCR_W + dx] = c;
                st->drawn++;
            } else {
                /* transparent and on screen: nothing to store */
            }
        }
    }
}

static void expect(const char *what, long got, long want)
{
    if (got != want) {
        fails++;
    }
    printf("%-22s got %ld want %ld %s\n", what, got, want,
           (got == want) ? "ok" : "BAD");
}

static void directed(void)
{
    struct blit_stats st;

    blit_clear(screen, (long)sizeof(screen), 0);
    st.drawn = 0L;
    st.clipped = 0L;
    expect("opaque in ring", (long)blit_count_opaque(&spr[0]), 37L);
    blit_sprite(screen, &spr[0], 10, 10, 0, &st);
    expect("ring drawn", st.drawn, 37L);
    expect("ring clipped", st.clipped, 0L);

    st.drawn = 0L;
    st.clipped = 0L;
    blit_sprite(screen, &spr[1], -2, -2, 0, &st);
    expect("check top-left drawn", st.drawn, 6L);
    expect("check top-left clip", st.clipped, 18L);

    st.drawn = 0L;
    st.clipped = 0L;
    blit_sprite(screen, &spr[2], 60, 44, 1, &st);
    expect("solid flipped drawn", st.drawn, 16L);
    expect("solid flipped clip", st.clipped, 0L);

    st.drawn = 0L;
    st.clipped = 0L;
    blit_sprite(screen, &spr[2], 62, -3, 0, &st);
    expect("right edge drawn", st.drawn, 2L);
    expect("right edge clipped", st.clipped, 14L);

    st.drawn = 0L;
    st.clipped = 0L;
    blit_sprite(screen, &spr[2], 100, 100, 0, &st);
    expect("off screen drawn", st.drawn, 0L);
    expect("off screen clipped", st.clipped, 16L);
}

static void randomised(void)
{
    struct blit_stats fast, slow;
    long n, mism = 0L, i;
    int s, x, y, flip;

    blit_clear(screen, (long)sizeof(screen), 0);
    blit_clear(refscr, (long)sizeof(refscr), 0);
    fast.drawn = fast.clipped = 0L;
    slow.drawn = slow.clipped = 0L;
    for (n = 0; n < NRAND; n++) {
        s = (int)next_rand(3L);
        x = (int)next_rand(90L) - 15;
        y = (int)next_rand(70L) - 12;
        flip = (int)next_rand(2L);
        blit_sprite(screen, &spr[s], x, y, flip, &fast);
        ref_blit(&spr[s], x, y, flip, &slow);
    }
    for (i = 0; i < (long)sizeof(screen); i++) {
        if (screen[i] != refscr[i]) {
            mism++;
        }
    }
    printf("random blits %ld, drawn %ld, clipped %ld\n", n, fast.drawn, fast.clipped);
    expect("random drawn match", fast.drawn, slow.drawn);
    expect("random clip match", fast.clipped, slow.clipped);
    expect("byte mismatches", mism, 0L);
    printf("checksum of screen %lu\n", blit_checksum(screen, (long)sizeof(screen)));
}

int main(void)
{
    build_sprites();
    directed();
    randomised();
    if (fails == 0) {
        printf("blit: all checks passed\n");
        return 0;
    }
    printf("blit: %d check(s) FAILED\n", fails);
    return 1;
}
