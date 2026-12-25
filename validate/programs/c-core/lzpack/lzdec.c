#include "lz.h"

#define MINLEN 3L

long lz_unpack(const unsigned char *in, long n, unsigned char *out, long cap)
{
    long ip = 0;
    long op = 0;
    long dist, len, i;
    int flags, bit;
    unsigned long w;

    while (ip < n) {
        flags = in[ip++];
        for (bit = 0; bit < 8 && ip < n; bit++) {
            if (flags & (1 << bit)) {
                if (ip + 2 > n)
                    return -1;
                w = ((unsigned long)in[ip] << 8) | (unsigned long)in[ip + 1];
                ip += 2;
                dist = (long)(w >> 4);
                len = (long)(w & 15UL) + MINLEN;
                if (dist == 0 || dist > op)
                    return -1;
                if (op + len > cap)
                    return -1;
                /* byte at a time, because the copy may read bytes it has just written */
                for (i = 0; i < len; i++) {
                    out[op] = out[op - dist];
                    op++;
                }
            } else {
                if (op >= cap)
                    return -1;
                out[op++] = in[ip++];
            }
        }
    }
    return op;
}
