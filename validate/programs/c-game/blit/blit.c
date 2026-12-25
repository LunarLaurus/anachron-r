#include "blit.h"

void blit_clear(unsigned char *dst, long n, unsigned char v)
{
    long i;

    for (i = 0; i < n; i++) {
        dst[i] = v;
    }
}

/* The visible rectangle is clipped once, so the inner loop needs no
   per-pixel bounds test. Clipped counts are taken from the whole sprite. */
void blit_sprite(unsigned char *dst, const struct sprite *sp, int x, int y,
                 int flip, struct blit_stats *st)
{
    int x0, y0, x1, y1, dx, dy, sx;
    long row, inside;
    unsigned char c;

    x0 = (x < 0) ? 0 : x;
    y0 = (y < 0) ? 0 : y;
    x1 = (x + sp->w > SCR_W) ? SCR_W : x + sp->w;
    y1 = (y + sp->h > SCR_H) ? SCR_H : y + sp->h;
    if (x1 < x0) {
        x1 = x0;
    }
    if (y1 < y0) {
        y1 = y0;
    }
    inside = (long)(x1 - x0) * (long)(y1 - y0);
    st->clipped += (long)sp->w * (long)sp->h - inside;
    for (dy = y0; dy < y1; dy++) {
        row = (long)dy * SCR_W;
        for (dx = x0; dx < x1; dx++) {
            sx = dx - x;
            if (flip) {
                sx = sp->w - 1 - sx;
            }
            c = sp->pix[(dy - y) * sp->w + sx];
            if (c != 0) {
                dst[row + dx] = c;
                st->drawn++;
            }
        }
    }
}

int blit_count_opaque(const struct sprite *sp)
{
    int i, n, total;

    total = sp->w * sp->h;
    n = 0;
    for (i = 0; i < total; i++) {
        if (sp->pix[i] != 0) {
            n++;
        }
    }
    return n;
}

/* Multiply-add checksum. Each step is reduced to 32 bits, so the value is
   the same whatever the width of int or long. */
unsigned long blit_checksum(const unsigned char *buf, long n)
{
    unsigned long h;
    long i;

    h = 0UL;
    for (i = 0; i < n; i++) {
        h = (h * 31UL + (unsigned long)buf[i]) & 0xffffffffUL;
    }
    return h;
}
