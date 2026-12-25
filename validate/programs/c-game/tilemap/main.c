/* corpus: tile map with wrapping camera scroll, viewport copy, costs and line-of-sight visibility
   exercises: dense switch with grouped cases, byte bit-sets with shifts and masks,
              struct pointers into nested loops, long coordinates with modulo,
              Bresenham integer loop with early returns, static const tables
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "tmap.h"

static struct tmap world;
static unsigned char view[VIEW_W * VIEW_H];
static unsigned char vis[VIS_BYTES];
static int fails = 0;
static unsigned long rng_state = 5150UL;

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
    printf("%-24s got %ld want %ld %s\n", what, got, want,
           (got == want) ? "ok" : "BAD");
}

static void basic_tests(void)
{
    struct camera cam;
    long sum = 0L;
    int x;

    expect("tile 5,0", (long)tile_at(&world, 5L, 0L), 3L);
    expect("tile 0,1", (long)tile_at(&world, 0L, 1L), 5L);
    expect("wrap x -1", (long)tile_at(&world, -1L, 0L),
           (long)tile_at(&world, MAP_W - 1L, 0L));
    expect("wrap y +MAP_H", (long)tile_at(&world, 3L, MAP_H + 2L),
           (long)tile_at(&world, 3L, 2L));
    expect("cost rock", (long)tile_cost(4), 99L);
    expect("cost water", (long)tile_cost(2), 9L);
    for (x = 0; x < VIEW_W; x++) {
        sum += (long)tile_cost(tile_at(&world, (long)x, 0L));
    }
    expect("row 0 cost sum", sum, 432L);
    cam.cx = 0L;
    cam.cy = 0L;
    cam_scroll(&cam, 5L, 0L);
    view_copy(&world, &cam, view);
    expect("view after +5 x", (long)view[0], 3L);
    cam.cx = MAP_W - 2L;
    cam_scroll(&cam, 4L, 0L);
    expect("camera wraps to", cam.cx, 2L);
    cam_scroll(&cam, -5L, 0L);
    expect("camera negative wrap", cam.cx, MAP_W - 3L);
    cam.cy = 1L;
    cam_scroll(&cam, 0L, -3L);
    expect("camera y wrap", cam.cy, MAP_H - 2L);
}

/* A 5x5 open area: radius 2 holds 13 tiles, and a wall at (3,2) hides
   only (4,2), since (4,1) and (4,3) are outside the radius. */
static void los_tests(void)
{
    struct tmap open;

    map_clear(&open, 0);
    vis_compute(&open, 2, 2, 2, vis);
    expect("open radius 2 count", (long)vis_count(vis), 13L);
    open.cell[2 * MAP_W + 3] = 7;
    vis_compute(&open, 2, 2, 2, vis);
    expect("behind wall count", (long)vis_count(vis), 12L);
    expect("wall tile itself", (long)vis_get(vis, 3, 2), 1L);
    expect("hidden tile", (long)vis_get(vis, 4, 2), 0L);
}

static void random_views(void)
{
    struct camera cam;
    long step, x, y, dx, dy, bad = 0L, total = 0L;
    cam.cx = 0L;
    cam.cy = 0L;
    for (step = 0; step < 200; step++) {
        dx = next_rand(9L) - 4L;        /* in this order: C leaves that of arguments open */
        dy = next_rand(7L) - 3L;
        cam_scroll(&cam, dx, dy);
        view_copy(&world, &cam, view);
        for (y = 0; y < VIEW_H; y++) {
            for (x = 0; x < VIEW_W; x++) {
                total++;
                if (view[y * VIEW_W + x] != (unsigned char)tile_at(&world, cam.cx + x, cam.cy + y)) {
                    bad++;
                }
            }
        }
    }
    expect("view mismatches", bad, 0L);
    expect("view tile total", total, 200L * VIEW_W * VIEW_H);
}

int main(void)
{
    int n;

    map_fill(&world);
    basic_tests();
    los_tests();
    random_views();
    vis_compute(&world, 20, 12, 6, vis);
    n = vis_count(vis);
    printf("visible from (20,12) r6: %d tiles\n", n);
    expect("viewer sees itself", (long)vis_get(vis, 20, 12), 1L);
    if (fails == 0) {
        printf("tilemap: all checks passed\n");
        return 0;
    }
    printf("tilemap: %d check(s) FAILED\n", fails);
    return 1;
}
