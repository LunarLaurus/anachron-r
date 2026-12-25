/* Byte-per-pixel sprite blitter for a small screen buffer. */
#ifndef BLIT_H
#define BLIT_H

#define SCR_W 64
#define SCR_H 48

struct sprite {
    int w;
    int h;
    const unsigned char *pix;   /* row-major, index 0 means transparent */
};

struct blit_stats {
    long drawn;     /* opaque pixels written */
    long clipped;   /* sprite pixels outside the screen, transparent ones included */
};

void blit_clear(unsigned char *dst, long n, unsigned char v);
void blit_sprite(unsigned char *dst, const struct sprite *sp, int x, int y,
                 int flip, struct blit_stats *st);
int blit_count_opaque(const struct sprite *sp);
unsigned long blit_checksum(const unsigned char *buf, long n);

#endif
