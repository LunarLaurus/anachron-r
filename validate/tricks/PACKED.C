/* Trick: #pragma pack(1) for file headers and hardware records.
 * Why: programmers mapped on-disk formats such as BMP, WAV and FLI headers onto C structs. Without packing,
 *      the compiler inserted padding and the record no longer matched the bytes read from disk.
 */
#include <stdio.h>
#include <string.h>

#pragma pack(1)
struct bmphead {
    unsigned char sig[2];
    unsigned long filesize;
    unsigned int reserved1;
    unsigned int reserved2;
    unsigned long offset;
    unsigned char tail;
};
#pragma pack()

struct unpacked {
    unsigned char sig[2];
    unsigned long filesize;
    unsigned int reserved1;
    unsigned int reserved2;
    unsigned long offset;
    unsigned char tail;
};

int main(void)
{
    struct bmphead h;
    unsigned char raw[16];
    int i;

    for (i = 0; i < 16; i++) {
        raw[i] = (unsigned char)(i * 3);
    }
    memcpy(&h, raw, sizeof(h));
    printf("packed %u unpacked %u\n", (unsigned)sizeof(h), (unsigned)sizeof(struct unpacked));
    printf("filesize %lu offset %lu\n", h.filesize, h.offset);
    return h.tail & 0x7F;
}
