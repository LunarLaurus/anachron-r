#include "pal.h"

/* Fade table: lut[level][v] = v * level / 16. Built once, so each pixel
   fade in the game loop is a single byte fetch. */
static unsigned char lut[17][256];

static long iabs(long v)
{
    return (v < 0L) ? -v : v;
}

void fade_build(void)
{
    int lvl, v;

    for (lvl = 0; lvl <= 16; lvl++) {
        for (v = 0; v < 256; v++) {
            lut[lvl][v] = (unsigned char)((v * lvl) / 16);
        }
    }
}

unsigned char fade_value(unsigned char v, int level)
{
    if (level < 0) {
        level = 0;
    }
    if (level > 16) {
        level = 16;
    }
    return lut[level][v];
}

void fade_palette(const struct rgb *src, struct rgb *dst, int n, int level)
{
    int i;

    for (i = 0; i < n; i++) {
        dst[i].r = fade_value(src[i].r, level);
        dst[i].g = fade_value(src[i].g, level);
        dst[i].b = fade_value(src[i].b, level);
    }
}

long dist_sq(struct rgb a, struct rgb b)
{
    long dr, dg, db;

    dr = (long)a.r - (long)b.r;
    dg = (long)a.g - (long)b.g;
    db = (long)a.b - (long)b.b;
    return dr * dr + dg * dg + db * db;
}

long dist_manhattan(struct rgb a, struct rgb b)
{
    return iabs((long)a.r - (long)b.r) + iabs((long)a.g - (long)b.g)
         + iabs((long)a.b - (long)b.b);
}

/* Returns the index of the closest entry. A tie keeps the lowest index,
   and an exact match returns at once. */
int nearest(const struct rgb *pal, int n, struct rgb q, dist_fn fn, long *best)
{
    int i, idx;
    long d, bd;

    idx = 0;
    bd = fn(pal[0], q);
    if (bd == 0L) {
        *best = 0L;
        return 0;
    }
    for (i = 1; i < n; i++) {
        d = fn(pal[i], q);
        if (d == 0L) {
            *best = 0L;
            return i;
        }
        if (d < bd) {
            bd = d;
            idx = i;
        }
    }
    *best = bd;
    return idx;
}

unsigned long pack_rgb(struct rgb c)
{
    return ((unsigned long)c.r << 16) | ((unsigned long)c.g << 8) | (unsigned long)c.b;
}

struct c555 to_555(struct rgb c)
{
    struct c555 out;

    out.r = c.r >> 3;
    out.g = c.g >> 3;
    out.b = c.b >> 3;
    return out;
}
