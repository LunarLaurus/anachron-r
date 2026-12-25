/* Polygon scan-line fill with float edge setup, and a per-pixel reference test. */
#ifndef RASTER_H
#define RASTER_H

#define FW 64
#define FH 48
#define MAXE 32

struct point {
    int x;
    int y;
};

/* An edge stored with its top end first, so ys < ye always holds. */
struct edge {
    float xs;
    float ys;
    float ye;
    float slope;
};

int build_edges(const struct point *pts, int n, struct edge *e);
float edge_x(const struct edge *e, float yc);
int raster_fill(unsigned char *fb, const struct point *pts, int n, unsigned char colour);
int inside_ref(const struct point *pts, int n, int px, int py);

#endif
