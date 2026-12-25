#ifndef LZ_H
#define LZ_H

/* Packs n bytes into out. Returns the packed length, or -1 if the
   output buffer (cap bytes) is too small for the worst case. */
long lz_pack(const unsigned char *in, long n, unsigned char *out, long cap);

/* Unpacks n bytes into out. Returns the unpacked length, or -1 when the
   stream is truncated, points before its own start, or would overflow. */
long lz_unpack(const unsigned char *in, long n, unsigned char *out, long cap);

#endif
