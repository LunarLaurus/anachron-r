/* Where pass.c's bump allocator puts things: its first byte and the blocks of VirtualAlloc(NULL, size). */
#ifndef VALLOC_H
#define VALLOC_H
#include <stdint.h>
#include <string.h>
/* The block starts at the next multiple of the granularity (a power of two) from *brk and is whole 4 KB pages long.
 * Windows uses 64 KB: the output of BCC32 5.x depends on the low 16 bits of these addresses (docs/quirks.md). The DOS
 * extender hosts of C 7.0 and VC 1.5 pass 1, which takes the block where the last one ended (HeapAlloc leaves that on
 * a 16 byte boundary) and leaves their addresses as they were. Returns 0, leaving *brk alone, when the block does not end by `end`. Sizes and breaks that the rounding would wrap are refused. */
/* room for a heap block of `size` bytes, its header and rounding below `end`, for any 32-bit size the guest asks for */
static int block_fits(uint32_t brk, uint32_t size, uint32_t end) { return (uint64_t)brk + size + 16 <= end; }

static inline uint32_t valloc_place(uint32_t *brk, uint32_t size, uint32_t end, uint32_t granularity) {
    uint32_t n, at;
    if (size > 0xfffff000u || *brk > UINT32_MAX - (granularity - 1)) return 0;
    n = (size + 0xfffu) & ~0xfffu; at = (*brk + granularity - 1) & ~(granularity - 1);
    if (at > end || n > end - at) return 0;
    *brk = at + n; return at;
}
static inline uint32_t valloc_for(uint32_t *brk, uint32_t size, uint32_t end, int windows) {
    return valloc_place(brk, size, end, windows ? 0x10000u : 1u);
}
/* Where a pass's heap starts. Both VC 1.5 front ends order some symbols by their address in memory, so the heap has to
 * fall where the original DPMI host put it. The C++ one's offset is calibrated against the original
 * (validate/test_parity.py), not derived: 0x1000 to 0x2100 give the original's objects over MFC, 0 and 0x3000 do not
 * (docs/quirks.md). */
static inline uint32_t pass_heap_start(const char *name, int std_layout, uint32_t heap) {
    return !std_layout && !strcmp(name, "C1XX3216") ? heap + 0x2000u : heap;
}
#endif
