/* Moves a PE image held at `image` by `delta`, as its relocation table says. */
#ifndef RELOC_H
#define RELOC_H
#include <stdint.h>
#include <string.h>
/* The table is `size` bytes at `rel`; a block shorter than its own header ends it. Returns 0 when the table, a block or
 * an address to change does not lie within the image_size bytes of the image (part of the image may have moved by then). */
static inline int pe_relocate(uint8_t *image, uint32_t image_size, uint32_t rel, uint32_t size, uint32_t delta) {
    uint32_t q, end, k;
    if (rel > image_size || size > image_size - rel) return 0;
    for (q = rel, end = rel + size; end - q >= 8; ) {
        uint32_t page, len, v; uint16_t e;
        memcpy(&page, image + q, 4); memcpy(&len, image + q + 4, 4);
        if (len < 8) break;
        if (len > end - q) return 0;
        for (k = 8; k + 2 <= len; k += 2) {
            memcpy(&e, image + q + k, 2);
            if (e >> 12 != 3) continue;
            if (image_size < 4 || page > image_size - 4 || (e & 0xfffu) > image_size - 4 - page) return 0;
            memcpy(&v, image + page + (e & 0xfff), 4); v += delta; memcpy(image + page + (e & 0xfff), &v, 4);
        }
        q += len;
    }
    return 1;
}
#endif
