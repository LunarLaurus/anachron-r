#include "rle.h"

/* A run of three or more equal bytes is worth coding as a repeat. Shorter
   runs go into literal blocks of up to 128 bytes. */
long rle_encode(const unsigned char *src, long n, unsigned char *dst, long cap)
{
    long i = 0L, o = 0L, run, count, k, start;

    while (i < n) {
        run = 1L;
        while (i + run < n && run < 130L && src[i + run] == src[i]) {
            run++;
        }
        if (run >= 3L) {
            if (o + 2L > cap) {
                return RLE_FULL;
            }
            dst[o++] = (unsigned char)(0x80L + run - 3L);
            dst[o++] = src[i];
            i += run;
        } else {
            start = i;
            count = 0L;
            while (i < n && count < 128L) {
                if (i + 2L < n && src[i] == src[i + 1] && src[i] == src[i + 2]) {
                    break;
                }
                i++;
                count++;
            }
            if (o + 1L + count > cap) {
                return RLE_FULL;
            }
            dst[o++] = (unsigned char)(count - 1L);
            for (k = 0L; k < count; k++) {
                dst[o++] = src[start + k];
            }
        }
    }
    return o;
}

/* Returns the decoded length, or RLE_TRUNC / RLE_FULL on a bad stream. */
long rle_decode(const unsigned char *src, long n, unsigned char *dst, long cap)
{
    long i = 0L, o = 0L, count, k;
    unsigned char op;

    while (i < n) {
        op = src[i++];
        switch (op >> 7) {
        case 0:
            count = (long)op + 1L;
            if (i + count > n) {
                return RLE_TRUNC;
            }
            if (o + count > cap) {
                return RLE_FULL;
            }
            for (k = 0L; k < count; k++) {
                dst[o++] = src[i++];
            }
            break;
        default:
            count = (long)(op - 0x80) + 3L;
            if (i >= n) {
                return RLE_TRUNC;
            }
            if (o + count > cap) {
                return RLE_FULL;
            }
            for (k = 0L; k < count; k++) {
                dst[o++] = src[i];
            }
            i++;
            break;
        }
    }
    return o;
}

/* Bytes wrap modulo 256, so the difference always fits in one byte. */
void delta_make(unsigned char *d, const unsigned char *from, const unsigned char *to, long n)
{
    long i;

    for (i = 0L; i < n; i++) {
        d[i] = (unsigned char)((int)to[i] - (int)from[i]);
    }
}

void delta_apply(unsigned char *frame, const unsigned char *d, long n)
{
    long i;

    for (i = 0L; i < n; i++) {
        frame[i] = (unsigned char)((int)frame[i] + (int)d[i]);
    }
}
