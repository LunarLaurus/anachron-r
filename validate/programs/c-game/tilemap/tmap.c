#include "tmap.h"

/* Flags for tile types 0..7, one table shared by visibility and movement. */
static const unsigned char flag_tab[8] = {
    0, 0, TF_WATER, 0, TF_BLOCK, TF_DOOR, 0, TF_BLOCK
};

static int iabs(int v)
{
    return (v < 0) ? -v : v;
}

void map_fill(struct tmap *m)
{
    int x, y;

    for (y = 0; y < MAP_H; y++)
        for (x = 0; x < MAP_W; x++)
            m->cell[y * MAP_W + x] = (unsigned char)((x * 7 + y * 13 + ((x * y) >> 2)) % 8);
}

void map_clear(struct tmap *m, int type)
{
    int i;

    for (i = 0; i < MAP_W * MAP_H; i++)
        m->cell[i] = (unsigned char)type;
}

/* Wraps both coordinates, so the map is a torus. Negative values are
   brought into range with a loop because % on negatives is not portable. */
int tile_at(const struct tmap *m, long x, long y)
{
    while (x < 0L) x += MAP_W;
    while (y < 0L) y += MAP_H;
    return m->cell[(int)(y % MAP_H) * MAP_W + (int)(x % MAP_W)];
}

int tile_flags(int t)
{
    return flag_tab[t & 7];
}

/* Dense switch covering 0..7, so a jump table is the likely code. */
int tile_cost(int t)
{
    switch (t) {
    case 0: case 1: return 1;
    case 2: return 9;
    case 3: return 3;
    case 4: return 99;
    case 5: case 6: return 2;
    case 7: return 99;
    default: return 0;
    }
}

void cam_scroll(struct camera *c, long dx, long dy)
{
    c->cx += dx;
    c->cy += dy;
    while (c->cx < 0L) c->cx += MAP_W;
    while (c->cy < 0L) c->cy += MAP_H;
    c->cx = c->cx % MAP_W;
    c->cy = c->cy % MAP_H;
}

void view_copy(const struct tmap *m, const struct camera *c, unsigned char *out)
{
    int x, y;

    for (y = 0; y < VIEW_H; y++)
        for (x = 0; x < VIEW_W; x++)
            out[y * VIEW_W + x] = (unsigned char)tile_at(m, c->cx + x, c->cy + y);
}

void vis_clear(unsigned char *bits)
{
    int i;

    for (i = 0; i < VIS_BYTES; i++) bits[i] = 0;
}

/* One bit per tile, numbered row by row. */
void vis_set(unsigned char *bits, int x, int y)
{
    int n = y * MAP_W + x;

    bits[n >> 3] |= (unsigned char)(1 << (n & 7));
}

int vis_get(const unsigned char *bits, int x, int y)
{
    int n = y * MAP_W + x;

    return (bits[n >> 3] >> (n & 7)) & 1;
}

int vis_count(const unsigned char *bits)
{
    int i, b, total = 0;

    for (i = 0; i < VIS_BYTES; i++)
        for (b = 0; b < 8; b++)
            total += (bits[i] >> b) & 1;
    return total;
}

/* Bresenham walk from viewer to target. Only tiles strictly between the
   two ends can block the line, so the target is always seen. */
int los(const struct tmap *m, int x0, int y0, int x1, int y1)
{
    int dx = iabs(x1 - x0), dy = -iabs(y1 - y0);
    int sx = (x0 < x1) ? 1 : -1, sy = (y0 < y1) ? 1 : -1;
    int err = dx + dy, e2;

    for (;;) {
        if (x0 == x1 && y0 == y1) return 1;
        e2 = 2 * err;
        if (e2 >= dy) { err += dy; x0 += sx; }
        if (e2 <= dx) { err += dx; y0 += sy; }
        if (x0 == x1 && y0 == y1) return 1;
        if (tile_flags(m->cell[y0 * MAP_W + x0]) & TF_BLOCK) return 0;
    }
}

void vis_compute(const struct tmap *m, int vx, int vy, int radius, unsigned char *bits)
{
    int dx, dy, x, y;

    vis_clear(bits);
    for (dy = -radius; dy <= radius; dy++) {
        for (dx = -radius; dx <= radius; dx++) {
            x = vx + dx;
            y = vy + dy;
            if (dx * dx + dy * dy > radius * radius) continue;
            if (x < 0 || y < 0 || x >= MAP_W || y >= MAP_H) continue;
            if (los(m, vx, vy, x, y)) vis_set(bits, x, y);
        }
    }
}
