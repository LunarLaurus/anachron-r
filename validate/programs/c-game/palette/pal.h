/* Palette helpers: integer fades through a lookup table, colour distance and
   nearest-colour search with a caller-chosen metric. */
#ifndef PAL_H
#define PAL_H

struct rgb {
    unsigned char r;
    unsigned char g;
    unsigned char b;
};

/* Colour metric chosen at run time through a function pointer. */
typedef long (*dist_fn)(struct rgb a, struct rgb b);

struct c555 {
    unsigned int r : 5;
    unsigned int g : 5;
    unsigned int b : 5;
};

long dist_sq(struct rgb a, struct rgb b);
long dist_manhattan(struct rgb a, struct rgb b);
void fade_build(void);
unsigned char fade_value(unsigned char v, int level);
void fade_palette(const struct rgb *src, struct rgb *dst, int n, int level);
int nearest(const struct rgb *pal, int n, struct rgb q, dist_fn fn, long *best);
unsigned long pack_rgb(struct rgb c);
struct c555 to_555(struct rgb c);

#endif
