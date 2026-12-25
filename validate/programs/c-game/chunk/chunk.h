/* Chunked binary container in memory. Chunk header: 4 byte ASCII tag,
   then a big-endian 32-bit payload length. All integers are big-endian. */
#ifndef CHUNK_H
#define CHUNK_H

#define CBUF 1024

#define KIND_SIGNED 1
#define KIND_UNSIGNED 2
struct cwriter {
    unsigned char buf[CBUF];
    long len;
    int overflow;
};

/* A tagged value: the kind says which member of the union is live. */
struct cvalue {
    int kind;
    union {
        long s;
        unsigned long u;
    } v;
};

void cw_init(struct cwriter *w);
long cw_open(struct cwriter *w, const char *tag);
void cw_close(struct cwriter *w, long mark);
void cw_u8(struct cwriter *w, unsigned long v);
void cw_u16(struct cwriter *w, unsigned long v);
void cw_u32(struct cwriter *w, unsigned long v);
void cw_value(struct cwriter *w, const struct cvalue *cv);

unsigned long get_u16(const unsigned char *p);
unsigned long get_u32(const unsigned char *p);
unsigned long adler32(const unsigned char *p, long n);

#endif
