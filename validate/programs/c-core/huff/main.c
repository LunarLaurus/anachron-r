/* corpus: Huffman coder with canonical codes, tree from repeated merges, table decoder
   exercises: recursion over a tree, bit shifts and masks on unsigned long,
   arrays of 256 entries indexed by byte, long accumulators, a switch on
   generated data kinds, early returns on bad input, byte stores into a
   zeroed bit buffer
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include <string.h>
#include "huff.h"

#define MAXDATA 6000
#define MAXENC 6500
#define NCASES 4
#define NTEXTWORDS 12

static unsigned char data[MAXDATA];
static unsigned char enc[MAXENC];
static unsigned char back[MAXDATA];
static long freq[256];
static struct huff_codes hc;
static struct huff_dec hd;

static const char *textwords[NTEXTWORDS] = {
    "the", "the", "the", "of", "and", "a", "huffman",
    "code", "tree", "bit", "symbol", "length"
};

static unsigned long lcg(unsigned long x)
{
    return (x * 1103UL + 12345UL) & 0xffffUL;
}

/* Words with a skewed distribution, so the lengths really differ */
static void make_text(long n)
{
    unsigned long x = 5UL;
    long i = 0, j, words = 0;
    const char *w;

    while (i < n) {
        x = lcg(x);
        w = textwords[(int)((x >> 4) % NTEXTWORDS)];
        for (j = 0; w[j] != '\0' && i < n; j++)
            data[i++] = (unsigned char)w[j];
        words++;
        if (i < n)
            data[i++] = (words % 9 == 0) ? '.' : ' ';
    }
}

/* AND of two bit fields leans towards zero bits, so the tree is lopsided */
static void make_skew(long n)
{
    unsigned long x = 3UL;
    long i;

    for (i = 0; i < n; i++) {
        x = lcg(x);
        data[i] = (unsigned char)((x >> 8) & (x >> 9) & 0xffUL);
    }
}

static void make_single(long n)
{
    long i;

    for (i = 0; i < n; i++)
        data[i] = 'z';
}

/* every byte value equally often, so every code has eight bits */
static void make_uniform(long n)
{
    long i;

    for (i = 0; i < n; i++)
        data[i] = (unsigned char)((i * 7) % 256);
}

static void make_case(int kind, long n)
{
    switch (kind) {
    case 0: make_text(n); break;
    case 1: make_skew(n); break;
    case 2: make_single(n); break;
    default: make_uniform(n); break;
    }
}

static const char *casenames[NCASES] = {
    "text", "skewed", "single", "uniform"
};

static const long casesizes[NCASES] = { 5000L, 4000L, 300L, 2560L };

static int run_case(int kind, long n, long *bits_out, int *maxlen_out,
                    int *distinct_out)
{
    long i, bits = 0L, got, expect = 0;
    int s, maxlen = -1, distinct = 0;

    *bits_out = 0L;
    *maxlen_out = 0;
    *distinct_out = 0;
    make_case(kind, n);
    for (s = 0; s < 256; s++)
        freq[s] = 0;
    for (i = 0; i < n; i++)
        freq[data[i]]++;
    for (s = 0; s < 256; s++)
        if (freq[s] > 0)
            distinct++;

    maxlen = huff_build(freq, &hc);
    if (maxlen < 0)
        return 0;
    huff_dec_init(&hd, &hc);
    bits = huff_encode(data, n, &hc, enc, (long)MAXENC);
    if (bits < 0)
        return 0;
    for (s = 0; s < 256; s++)
        expect += freq[s] * (long)hc.len[s];
    got = huff_decode(enc, bits, n, &hd, back);

    *bits_out = bits;
    *maxlen_out = maxlen;
    *distinct_out = distinct;
    return expect == bits && got == bits
        && (n == 0 || memcmp(data, back, (size_t)n) == 0);
}

/* Kraft equality holds for a complete prefix code with two or more symbols */
static int kraft_ok(void)
{
    unsigned long sum = 0UL;
    int s, distinct = 0;

    for (s = 0; s < 256; s++) {
        if (hc.len[s] > 0) {
            sum += 1UL << (HUFF_MAXBITS - hc.len[s]);
            distinct++;
        }
    }
    return distinct < 2 || sum == (1UL << HUFF_MAXBITS);
}

int main(void)
{
    int k, passed = 0, maxlen = 0, distinct = 0;
    long bits = 0L, n, tenths;
    int ok, kr;

    printf("huffman round trips, %d data sets\n", NCASES);
    for (k = 0; k < NCASES; k++) {
        n = casesizes[k];
        ok = run_case(k, n, &bits, &maxlen, &distinct);
        kr = kraft_ok();
        tenths = n > 0 ? (bits * 10L) / n : 0L;
        printf("%-7s %5ld symbols %3d distinct, longest code %2d, "
               "%6ld bits, %ld.%ld bits each, %s\n",
               casenames[k], (long)n, distinct, maxlen, (long)bits,
               tenths / 10L, tenths % 10L,
               ok && kr ? "round trip ok" : "FAILED");
        if (ok && kr)
            passed++;
    }
    printf("%d of %d data sets round tripped\n", passed, NCASES);
    return passed == NCASES ? 0 : 1;
}
