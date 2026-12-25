#include "crc.h"

#define POLY 0xedb88320UL
#define MASK32 0xffffffffUL

static unsigned long table[256];

/* Builds the table at run time from the reflected polynomial, so no
   large constant block has to sit in the data segment. */
void crc32_init(void)
{
    unsigned long c;
    int n, k;

    for (n = 0; n < 256; n++) {
        c = (unsigned long)n;
        for (k = 0; k < 8; k++) {
            if (c & 1UL)
                c = POLY ^ (c >> 1);
            else
                c = c >> 1;
        }
        table[n] = c & MASK32;
    }
}

unsigned long crc32_table_entry(int n)
{
    return table[n & 255];
}

/* The running value is kept inverted between calls, which lets a
   buffer be checksummed in pieces with the same result. */
unsigned long crc32_update(unsigned long crc, const unsigned char *buf,
                           unsigned long len)
{
    unsigned long i;

    crc ^= MASK32;
    for (i = 0; i < len; i++)
        crc = (table[(crc ^ buf[i]) & 0xffUL] ^ (crc >> 8)) & MASK32;
    return crc ^ MASK32;
}

/* Slow reference used to cross check the table driven version. */
unsigned long crc32_bitwise(unsigned long crc, const unsigned char *buf,
                            unsigned long len)
{
    unsigned long i;
    int k;

    crc ^= MASK32;
    for (i = 0; i < len; i++) {
        crc ^= (unsigned long)buf[i];
        for (k = 0; k < 8; k++) {
            if (crc & 1UL)
                crc = (crc >> 1) ^ POLY;
            else
                crc = crc >> 1;
        }
        crc &= MASK32;
    }
    return crc ^ MASK32;
}
