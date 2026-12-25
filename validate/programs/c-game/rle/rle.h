/* Run-length coder for 8-bit image rows, plus frame-to-frame byte deltas.
   Opcode below 0x80: a literal run of op+1 bytes follows.
   Opcode 0x80 or above: the next byte repeats (op-0x80)+3 times. */
#ifndef RLE_H
#define RLE_H

#define RLE_TRUNC (-1L)
#define RLE_FULL (-2L)

long rle_encode(const unsigned char *src, long n, unsigned char *dst, long cap);
long rle_decode(const unsigned char *src, long n, unsigned char *dst, long cap);
void delta_make(unsigned char *d, const unsigned char *from, const unsigned char *to, long n);
void delta_apply(unsigned char *frame, const unsigned char *d, long n);

#endif
