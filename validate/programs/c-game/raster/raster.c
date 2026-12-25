#include "raster.h"

/* Horizontal edges never cross a scan line, so they are dropped. The slope
   is dx/dy computed once in float; both fill paths read the same value. */
int build_edges(const struct point *pts, int n, struct edge *e)
{
    int i, k = 0;
    const struct point *a, *b;

    for (i = 0; i < n; i++) {
        a = &pts[i];
        b = &pts[(i + 1) % n];
        if (a->y == b->y) {
            continue;
        }
        if (a->y > b->y) {
            const struct point *t = a;
            a = b;
            b = t;
        }
        e[k].xs = (float)a->x;
        e[k].ys = (float)a->y;
        e[k].ye = (float)b->y;
        e[k].slope = (float)(b->x - a->x) / (float)(b->y - a->y);
        k++;
    }
    return k;
}

/* Each step is stored in a volatile float, so every target rounds the
   same way: x87 would otherwise keep extra precision between the steps. */
float edge_x(const struct edge *e, float yc)
{
    volatile float d, p, r;

    d = yc - e->ys;
    p = d * e->slope;
    r = e->xs + p;
    return r;
}

/* Smallest integer not below v. Values here are small, so the truncation
   toward zero of (long) is safe for both signs. */
static int ceil_int(float v)
{
    long t = (long)v;

    if ((float)t < v) {
        t++;
    }
    return (int)t;
}

/* Scan line: collect crossings at the row centre, sort them, and fill
   the spans between pairs. Pixel x lies in a span when xs <= x+0.5 < xe. */
int raster_fill(unsigned char *fb, const struct point *pts, int n, unsigned char colour)
{
    struct edge e[MAXE];
    float xs[MAXE], t;
    int ne, row, k, i, j, a, b, x, filled = 0;
    float yc;

    ne = build_edges(pts, n, e);
    for (row = 0; row < FH; row++) {
        yc = (float)row + 0.5f;
        k = 0;
        for (i = 0; i < ne; i++) {
            if (e[i].ys < yc && yc < e[i].ye) {
                xs[k] = edge_x(&e[i], yc);
                for (j = k; j > 0 && xs[j - 1] > xs[j]; j--) {
                    t = xs[j - 1];
                    xs[j - 1] = xs[j];
                    xs[j] = t;
                }
                k++;
            }
        }
        for (i = 0; i + 1 < k; i += 2) {
            a = ceil_int(xs[i] - 0.5f);
            b = ceil_int(xs[i + 1] - 0.5f);
            if (a < 0) a = 0;
            if (b > FW) b = FW;
            for (x = a; x < b; x++) {
                fb[row * FW + x] = colour;
                filled++;
            }
        }
    }
    return filled;
}

/* Even-odd test with a ray to the right. Same edges and same comparison
   as the scan line, but done one pixel at a time. */
int inside_ref(const struct point *pts, int n, int px, int py)
{
    struct edge e[MAXE];
    int ne, i, hits = 0;
    float xc = (float)px + 0.5f, yc = (float)py + 0.5f;

    ne = build_edges(pts, n, e);
    for (i = 0; i < ne; i++) {
        if (e[i].ys < yc && yc < e[i].ye && edge_x(&e[i], yc) > xc) {
            hits++;
        }
    }
    return hits & 1;
}
