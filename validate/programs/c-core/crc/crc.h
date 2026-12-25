#ifndef CRC_H
#define CRC_H

/* All checksums are held in unsigned long and masked to 32 bits, so the
   same values come out on 16 bit and 32 bit int targets. */

void crc32_init(void);
unsigned long crc32_table_entry(int n);
unsigned long crc32_update(unsigned long crc, const unsigned char *buf,
                           unsigned long len);
unsigned long crc32_bitwise(unsigned long crc, const unsigned char *buf,
                            unsigned long len);
unsigned long adler32_sum(const unsigned char *buf, unsigned long len);
unsigned long adler32_naive(const unsigned char *buf, unsigned long len);

#endif
