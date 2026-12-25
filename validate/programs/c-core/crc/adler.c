#include "crc.h"

#define ADLER_MOD 65521UL
/* Largest block for which the sums cannot pass 32 bits before reduction */
#define ADLER_NMAX 5552UL

/* The modulo is applied once per block instead of once per byte, and the
   inner loop is unrolled by four, which keeps the adds in registers. */
unsigned long adler32_sum(const unsigned char *buf, unsigned long len)
{
    unsigned long a = 1UL;
    unsigned long b = 0UL;
    unsigned long chunk;

    while (len > 0UL) {
        chunk = len < ADLER_NMAX ? len : ADLER_NMAX;
        len -= chunk;
        while (chunk >= 4UL) {
            a += buf[0]; b += a;
            a += buf[1]; b += a;
            a += buf[2]; b += a;
            a += buf[3]; b += a;
            buf += 4;
            chunk -= 4UL;
        }
        while (chunk > 0UL) {
            a += *buf;
            b += a;
            buf++;
            chunk--;
        }
        a %= ADLER_MOD;
        b %= ADLER_MOD;
    }
    return (b << 16) | a;
}

/* Reduces on every byte. Slow, but obviously correct. */
unsigned long adler32_naive(const unsigned char *buf, unsigned long len)
{
    unsigned long a = 1UL;
    unsigned long b = 0UL;
    unsigned long i;

    for (i = 0; i < len; i++) {
        a = (a + buf[i]) % ADLER_MOD;
        b = (b + a) % ADLER_MOD;
    }
    return (b << 16) | a;
}
