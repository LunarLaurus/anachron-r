#include "chunk.h"

static void put_byte(struct cwriter *w, unsigned long b)
{
    if (w->len < CBUF) {
        w->buf[w->len] = (unsigned char)(b & 0xffUL);
        w->len++;
    } else {
        w->overflow = 1;
    }
}

/* Writes an integer one byte at a time, most significant byte first. */
static void put_be(struct cwriter *w, unsigned long v, int nbytes)
{
    int shift;

    for (shift = (nbytes - 1) * 8; shift >= 0; shift -= 8) put_byte(w, (v >> shift) & 0xffUL);
}

void cw_init(struct cwriter *w)
{ w->len = 0L; w->overflow = 0; }

/* Returns the offset of the length field, which cw_close fills in later. */
long cw_open(struct cwriter *w, const char *tag)
{
    long mark;
    int k;

    for (k = 0; k < 4; k++) put_byte(w, (unsigned long)(unsigned char)tag[k]);
    mark = w->len;
    put_be(w, 0UL, 4);
    return mark;
}

void cw_close(struct cwriter *w, long mark)
{
    unsigned long n;
    int k;

    n = (unsigned long)(w->len - (mark + 4));
    for (k = 0; k < 4; k++) w->buf[mark + k] = (unsigned char)((n >> (24 - 8 * k)) & 0xffUL);
}

void cw_u8(struct cwriter *w, unsigned long v)
{ put_be(w, v, 1); }

void cw_u16(struct cwriter *w, unsigned long v)
{ put_be(w, v, 2); }

void cw_u32(struct cwriter *w, unsigned long v)
{ put_be(w, v, 4); }

/* Signed values lie in +/-2^30, so adding a bias of 2^30 keeps them in
   range of a 32-bit long and avoids converting a negative to unsigned. */
void cw_value(struct cwriter *w, const struct cvalue *cv)
{
    if (cv->kind == KIND_SIGNED) {
        cw_u8(w, KIND_SIGNED);
        cw_u32(w, (unsigned long)(cv->v.s + 0x40000000L));
    } else {
        cw_u8(w, KIND_UNSIGNED);
        cw_u32(w, cv->v.u);
    }
}

unsigned long get_u16(const unsigned char *p)
{
    return ((unsigned long)p[0] << 8) | (unsigned long)p[1];
}

unsigned long get_u32(const unsigned char *p)
{
    return ((unsigned long)p[0] << 24) | ((unsigned long)p[1] << 16)
         | ((unsigned long)p[2] << 8) | (unsigned long)p[3];
}

unsigned long adler32(const unsigned char *p, long n)
{
    unsigned long a = 1UL, b = 0UL;
    long i;

    for (i = 0; i < n; i++) {
        a = (a + p[i]) % 65521UL;
        b = (b + a) % 65521UL;
    }
    return (b << 16) | a;
}
