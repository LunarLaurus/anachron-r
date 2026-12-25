/* corpus: LZ77 style packer and unpacker, round trip over several kinds of data
   exercises: flag bytes and bit tests in loops, 12 bit fields packed into
   16 bit words, overlapping copies, a static hash table of longs, early
   returns on bounds failures, pointer arithmetic on byte buffers
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include <string.h>
#include "lz.h"

#define MAXIN 8000
#define MAXPACK 9200
#define NWORDS 15
#define NKINDS 6

static unsigned char source[MAXIN];
static unsigned char packed[MAXPACK];
static unsigned char back[MAXIN];

static const char *words[NWORDS] = {
    "the", "packer", "window", "match", "literal", "flag", "byte",
    "distance", "copy", "round", "trip", "of", "data", "and", "bits"
};

static const char *kindnames[NKINDS] = {
    "empty", "single", "runs", "text", "noise", "period"
};

static const long kindsizes[NKINDS] = { 0L, 1L, 5000L, 7000L, 4000L, 6000L };

/* Small 16 bit generator, deterministic, so the data never changes */
static unsigned long lcg_next(unsigned long x)
{
    return (x * 1103UL + 12345UL) & 0xffffUL;
}

static void make_runs(long n)
{
    long i;

    for (i = 0; i < n; i++)
        source[i] = (unsigned char)('A' + (i / 37) % 3);
}

static void make_text(long n)
{
    unsigned long x = 7UL;
    long i = 0;
    const char *w;
    long j;

    while (i < n) {
        x = lcg_next(x);
        w = words[(int)((x >> 4) % NWORDS)];
        for (j = 0; w[j] != '\0' && i < n; j++)
            source[i++] = (unsigned char)w[j];
        if (i < n)
            source[i++] = ' ';
    }
}

static void make_noise(long n)
{
    unsigned long x = 99UL;
    long i;

    for (i = 0; i < n; i++) {
        x = lcg_next(x);
        source[i] = (unsigned char)(x >> 8);
    }
}

static void make_period(long n)
{
    static const char pat[] = "abcdefg";
    long i;

    for (i = 0; i < n; i++)
        source[i] = (unsigned char)pat[i % 7];
}

static void make_input(int kind, long n)
{
    switch (kind) {
    case 0:
    case 1:
        if (n > 0)
            source[0] = 'x';
        break;
    case 2: make_runs(n); break;
    case 3: make_text(n); break;
    case 4: make_noise(n); break;
    default: make_period(n); break;
    }
}

/* Feeds a stream whose first match points before the start of the output,
   which the unpacker must refuse rather than read stray memory */
static int corrupt_is_rejected(void)
{
    static const unsigned char bad[3] = { 0x01, 0x00, 0x10 };
    unsigned char dummy[16];
    long r = lz_unpack(bad, 3L, dummy, 16L);

    return r == -1L;
}

int main(void)
{
    int k;
    int ok_count = 0;
    long n, pn, bn, pct;
    int ok;
    int shrank;

    printf("lz round trips, %d kinds of data\n", NKINDS);
    for (k = 0; k < NKINDS; k++) {
        n = kindsizes[k];
        make_input(k, n);
        pn = lz_pack(source, n, packed, (long)MAXPACK);
        bn = pn < 0 ? -1L : lz_unpack(packed, pn, back, (long)MAXIN);
        ok = pn >= 0 && bn == n && (n == 0 || memcmp(source, back, (size_t)n) == 0);
        pct = n > 0 && pn >= 0 ? (pn * 100L) / n : 0L;
        shrank = pn >= 0 && pn < n;
        printf("%-7s in %5ld  packed %5ld  %3ld%%  %s\n", kindnames[k],
               (long)n, (long)pn, (long)pct, ok ? "round trip ok" : "MISMATCH");
        if (ok)
            ok_count++;
        if (k == 2 || k == 3 || k == 5) {
            if (!shrank) {
                printf("  expected %s data to shrink\n", kindnames[k]);
                ok = 0;
                ok_count--;
            }
        }
    }
    printf("%d of %d kinds round tripped\n", ok_count, NKINDS);
    printf("corrupt stream rejected: %s\n", corrupt_is_rejected() ? "yes" : "no");
    return (ok_count == NKINDS && corrupt_is_rejected()) ? 0 : 1;
}
