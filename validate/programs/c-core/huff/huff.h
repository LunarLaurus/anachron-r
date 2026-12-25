#ifndef HUFF_H
#define HUFF_H

/* Longest code the builder will accept. Codes are kept in unsigned long,
   so this stays well inside 32 bits. */
#define HUFF_MAXBITS 24

struct huff_codes {
    unsigned char len[256];     /* code length per byte value, 0 if unused */
    unsigned long code[256];    /* canonical code, MSB first */
    int maxlen;
};

struct huff_dec {
    long count[HUFF_MAXBITS + 1];   /* number of codes of each length */
    unsigned char sym[256];         /* symbols sorted by (length, value) */
};

/* Returns the longest code length, or -1 if the tree is too deep. */
int huff_build(const long *freq, struct huff_codes *hc);

void huff_dec_init(struct huff_dec *d, const struct huff_codes *hc);

/* Returns the number of bits written, or -1 for a symbol without a code
   or when the output (cap bytes) is too small. */
long huff_encode(const unsigned char *in, long n, const struct huff_codes *hc,
                 unsigned char *out, long cap);

/* Returns the number of bits consumed, or -1 on a truncated or bad stream. */
long huff_decode(const unsigned char *in, long nbits, long nsyms,
                 const struct huff_dec *d, unsigned char *out);

#endif
