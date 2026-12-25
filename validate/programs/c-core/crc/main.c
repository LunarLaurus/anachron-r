/* corpus: CRC-32 with a run time table, a bitwise reference, and Adler-32
   exercises: 32 bit masking in unsigned long, 256 entry table built by loop,
   unrolled byte loops with a tail, incremental checksums over split buffers,
   shifts and xors, a fixed size static buffer
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include <string.h>
#include "crc.h"

#define NDATA 20000

static unsigned char data[NDATA];

struct vec {
    const char *text;
    unsigned long crc;
    unsigned long adler;
};

/* Reference values, checked against an independent implementation */
static const struct vec vecs[] = {
    { "", 0x00000000UL, 0x00000001UL },
    { "abc", 0x352441c2UL, 0x024d0127UL },
    { "123456789", 0xcbf43926UL, 0x091e01deUL },
    { "Wikipedia", 0xadaac02eUL, 0x11e60398UL },
    { "The quick brown fox jumps over the lazy dog",
      0x414fa339UL, 0x5bdc0fdaUL }
};

static int fails = 0;

static void check(const char *what, unsigned long got, unsigned long want)
{
    if (got != want) {
        printf("FAIL %s: got %08lx want %08lx\n", what,
               (unsigned long)got, (unsigned long)want);
        fails++;
    }
}

/* A small generator gives a buffer with no short period, so the
   checksums depend on every byte. */
static void fill_data(void)
{
    unsigned long x = 1UL;
    unsigned long i;

    for (i = 0; i < NDATA; i++) {
        x = (x * 1103UL + 12345UL) & 0xffffUL;
        data[i] = (unsigned char)(x >> 8);
    }
}

int main(void)
{
    int i;
    unsigned long c, a, split;
    unsigned long bigc, bigb, bigad, bigan;
    unsigned long n;

    crc32_init();
    check("table[1]", crc32_table_entry(1), 0x77073096UL);

    for (i = 0; i < (int)(sizeof vecs / sizeof vecs[0]); i++) {
        n = (unsigned long)strlen(vecs[i].text);
        c = crc32_update(0UL, (const unsigned char *)vecs[i].text, n);
        a = adler32_sum((const unsigned char *)vecs[i].text, n);
        printf("vector %d: crc32 %08lx adler32 %08lx\n", i,
               (unsigned long)c, (unsigned long)a);
        check("crc vector", c, vecs[i].crc);
        check("adler vector", a, vecs[i].adler);
        check("bitwise vector",
              crc32_bitwise(0UL, (const unsigned char *)vecs[i].text, n),
              vecs[i].crc);
        check("naive adler vector",
              adler32_naive((const unsigned char *)vecs[i].text, n),
              vecs[i].adler);
    }

    /* the same bytes fed in two pieces must give the same checksum */
    split = crc32_update(0UL, (const unsigned char *)"12345", 5UL);
    split = crc32_update(split, (const unsigned char *)"6789", 4UL);
    check("split crc", split, 0xcbf43926UL);
    printf("split crc32 of 123456789 = %08lx\n", (unsigned long)split);

    fill_data();
    bigc = crc32_update(0UL, data, NDATA);
    bigb = crc32_bitwise(0UL, data, NDATA);
    bigad = adler32_sum(data, NDATA);
    bigan = adler32_naive(data, NDATA);
    check("big crc", bigc, 0xf00c3609UL);
    check("big crc bitwise", bigb, bigc);
    check("big adler", bigad, 0x8116df0fUL);
    check("big adler naive", bigan, bigad);
    printf("%d bytes: crc32 %08lx (bitwise %08lx)\n", NDATA,
           (unsigned long)bigc, (unsigned long)bigb);
    printf("%d bytes: adler32 %08lx (naive %08lx)\n", NDATA,
           (unsigned long)bigad, (unsigned long)bigan);

    split = crc32_update(0UL, data, 7777UL);
    split = crc32_update(split, data + 7777, NDATA - 7777UL);
    check("big split", split, bigc);
    printf("split at 7777 gives the same crc32: %s\n",
           split == bigc ? "yes" : "no");

    printf("%d checks failed\n", fails);
    return fails ? 1 : 0;
}
