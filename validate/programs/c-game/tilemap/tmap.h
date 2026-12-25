/* Tile map with wrapping scroll, a viewport copy and line-of-sight visibility bits. */
#ifndef TMAP_H
#define TMAP_H

#define MAP_W 40
#define MAP_H 24
#define VIEW_W 16
#define VIEW_H 10
#define VIS_BYTES ((MAP_W * MAP_H + 7) / 8)

#define TF_BLOCK 1
#define TF_WATER 2
#define TF_DOOR 4

struct tmap {
    unsigned char cell[MAP_W * MAP_H];
};

struct camera {
    long cx;
    long cy;
};

void map_fill(struct tmap *m);
void map_clear(struct tmap *m, int type);
int tile_at(const struct tmap *m, long x, long y);
int tile_flags(int t);
int tile_cost(int t);
void cam_scroll(struct camera *c, long dx, long dy);
void view_copy(const struct tmap *m, const struct camera *c, unsigned char *out);
void vis_clear(unsigned char *bits);
void vis_set(unsigned char *bits, int x, int y);
int vis_get(const unsigned char *bits, int x, int y);
int vis_count(const unsigned char *bits);
int los(const struct tmap *m, int x0, int y0, int x1, int y1);
void vis_compute(const struct tmap *m, int vx, int vy, int radius, unsigned char *bits);

#endif
