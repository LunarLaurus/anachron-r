#include <string.h>
#include "huff.h"

#define MAXNODE 511

/* Leaves occupy the first 256 slots at most, merged nodes come after.
   A leaf has nl set to -1 and keeps its byte value in nr. */
static long nw[MAXNODE];
static int nl[MAXNODE];
static int nr[MAXNODE];
static int live[MAXNODE];

static int set_depths(int node, int depth, struct huff_codes *hc)
{
    if (nl[node] < 0) {
        if (depth > HUFF_MAXBITS)
            return -1;
        hc->len[nr[node]] = (unsigned char)depth;
        return 0;
    }
    if (set_depths(nl[node], depth + 1, hc) != 0)
        return -1;
    return set_depths(nr[node], depth + 1, hc);
}

/* Repeatedly merges the two lightest live nodes. Ties go to the lower
   index, so the tree, and therefore the output, is the same every run. */
static int merge_all(const long *freq, struct huff_codes *hc)
{
    int nlive = 0, nnodes = 0, s, i, ia, ib, a, b;

    for (s = 0; s < 256; s++) {
        if (freq[s] > 0) {
            nw[nnodes] = freq[s];
            nl[nnodes] = -1;
            nr[nnodes] = s;
            live[nlive++] = nnodes;
            nnodes++;
        }
    }
    if (nlive == 1) {
        hc->len[nr[live[0]]] = 1;   /* a lone symbol still needs one bit */
        return 0;
    }
    while (nlive > 1) {
        ia = 0;
        for (i = 1; i < nlive; i++)
            if (nw[live[i]] < nw[live[ia]])
                ia = i;
        ib = ia == 0 ? 1 : 0;
        for (i = 0; i < nlive; i++)
            if (i != ia && nw[live[i]] < nw[live[ib]])
                ib = i;
        a = live[ia];
        b = live[ib];
        nw[nnodes] = nw[a] + nw[b];
        nl[nnodes] = a;
        nr[nnodes] = b;
        live[ia] = nnodes++;
        /* the last slot may be the one just overwritten, and this still works */
        live[ib] = live[nlive - 1];
        nlive--;
    }
    return set_depths(live[0], 0, hc);
}

int huff_build(const long *freq, struct huff_codes *hc)
{
    long blcount[HUFF_MAXBITS + 2];
    unsigned long next[HUFF_MAXBITS + 2];
    unsigned long code = 0UL;
    int s, bits, maxlen = 0;

    memset(hc, 0, sizeof *hc);
    if (merge_all(freq, hc) != 0)
        return -1;
    for (s = 0; s < 256; s++)
        if (hc->len[s] > maxlen)
            maxlen = hc->len[s];
    hc->maxlen = maxlen;

    /* canonical assignment: codes of one length are consecutive, in
       byte order, so only the lengths need to be stored */
    for (bits = 0; bits <= HUFF_MAXBITS + 1; bits++)
        blcount[bits] = 0;
    for (s = 0; s < 256; s++)
        if (hc->len[s] > 0)
            blcount[hc->len[s]]++;
    for (bits = 1; bits <= maxlen; bits++) {
        code = (code + (unsigned long)blcount[bits - 1]) << 1;
        next[bits] = code;
    }
    for (s = 0; s < 256; s++) {
        if (hc->len[s] > 0) {
            hc->code[s] = next[hc->len[s]];
            next[hc->len[s]]++;
        }
    }
    return maxlen;
}

void huff_dec_init(struct huff_dec *d, const struct huff_codes *hc)
{
    long offs[HUFF_MAXBITS + 2];
    int s, l;

    for (l = 0; l <= HUFF_MAXBITS; l++)
        d->count[l] = 0;
    for (s = 0; s < 256; s++)
        if (hc->len[s] > 0)
            d->count[hc->len[s]]++;
    offs[1] = 0;
    for (l = 1; l < HUFF_MAXBITS; l++)
        offs[l + 1] = offs[l] + d->count[l];
    for (s = 0; s < 256; s++)
        if (hc->len[s] > 0)
            d->sym[offs[hc->len[s]]++] = (unsigned char)s;
}

long huff_encode(const unsigned char *in, long n, const struct huff_codes *hc,
                 unsigned char *out, long cap)
{
    long i, bitpos = 0;
    int s, l, k;
    unsigned long v;

    memset(out, 0, (size_t)cap);
    for (i = 0; i < n; i++) {
        s = in[i];
        l = hc->len[s];
        if (l == 0)
            return -1;
        v = hc->code[s];
        for (k = l - 1; k >= 0; k--) {
            if (bitpos >= cap * 8L)
                return -1;
            if ((v >> k) & 1UL)
                out[bitpos >> 3] |= (unsigned char)(0x80 >> (bitpos & 7L));
            bitpos++;
        }
    }
    return bitpos;
}

static int read_bit(const unsigned char *in, long nbits, long *pos)
{
    int b;

    if (*pos >= nbits)
        return -1;
    b = (in[*pos >> 3] >> (7 - (int)(*pos & 7L))) & 1;
    (*pos)++;
    return b;
}

/* Walks the canonical code one bit at a time. At each length the codes
   form a contiguous range, so a range test decides when the code ends. */
static int next_sym(const struct huff_dec *d, const unsigned char *in,
                    long nbits, long *pos)
{
    long code = 0, first = 0, index = 0, cnt;
    int l, b;

    for (l = 1; l <= HUFF_MAXBITS; l++) {
        b = read_bit(in, nbits, pos);
        if (b < 0)
            return -1;
        code |= (long)b;
        cnt = d->count[l];
        if (code - first < cnt)
            return d->sym[index + (code - first)];
        index += cnt;
        first += cnt;
        first <<= 1;
        code <<= 1;
    }
    return -1;
}

long huff_decode(const unsigned char *in, long nbits, long nsyms,
                 const struct huff_dec *d, unsigned char *out)
{
    long pos = 0, i;
    int s;

    for (i = 0; i < nsyms; i++) {
        s = next_sym(d, in, nbits, &pos);
        if (s < 0)
            return -1;
        out[i] = (unsigned char)s;
    }
    return pos;
}
