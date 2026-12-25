#include "lz.h"

#define WINDOW 4095L
#define MAXLEN 18L
#define MINLEN 3L
#define HASHSIZE 1024UL
#define GROUPMAX 17L

/* Greedy LZ77 with a one slot hash of three bytes. Items come in groups
   of eight, each group led by a flag byte whose bit is set for a match.
   A match is a 16 bit word: the high 12 bits hold the distance and the
   low 4 bits hold the length minus three. */

static long head[HASHSIZE];

static unsigned long hash3(const unsigned char *p)
{
    /* the shifts are done in unsigned long so that they cannot overflow
       a 16 bit int */
    return (((unsigned long)p[0] << 8) ^ ((unsigned long)p[1] << 4)
            ^ (unsigned long)p[2]) & (HASHSIZE - 1UL);
}

static long match_len(const unsigned char *in, long n, long cand, long pos)
{
    long len = 0;

    /* the source may overlap the destination, which the decoder copes with */
    while (len < MAXLEN && pos + len < n && in[cand + len] == in[pos + len])
        len++;
    return len;
}

static void insert_at(const unsigned char *in, long n, long pos)
{
    if (pos + MINLEN <= n)
        head[hash3(in + pos)] = pos;
}

long lz_pack(const unsigned char *in, long n, unsigned char *out, long cap)
{
    long pos = 0;
    long olen = 0;
    long flagpos, cand, len, dist, k;
    int count, flags;
    unsigned long i;

    for (i = 0; i < HASHSIZE; i++)
        head[i] = -1L;

    while (pos < n) {
        if (olen + GROUPMAX > cap)
            return -1;
        flagpos = olen;
        out[olen++] = 0;
        flags = 0;
        for (count = 0; count < 8 && pos < n; count++) {
            cand = -1L;
            len = 0;
            if (pos + MINLEN <= n) {
                cand = head[hash3(in + pos)];
                insert_at(in, n, pos);
                if (cand >= 0 && pos - cand <= WINDOW)
                    len = match_len(in, n, cand, pos);
            }
            if (len >= MINLEN) {
                dist = pos - cand;
                out[olen++] = (unsigned char)((dist >> 4) & 0xffL);
                out[olen++] = (unsigned char)(((dist & 15L) << 4)
                                              | (len - MINLEN));
                flags |= 1 << count;
                /* index the bytes covered by the match so later text can refer to them */
                for (k = 1; k < len; k++)
                    insert_at(in, n, pos + k);
                pos += len;
            } else {
                out[olen++] = in[pos];
                pos++;
            }
        }
        out[flagpos] = (unsigned char)flags;
    }
    return olen;
}
