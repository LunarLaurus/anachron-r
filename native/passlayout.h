/* Where the original's DOS extender puts the front ends of a standard PE32 toolset (Visual C++ 1.5): the image at
 * 5E000, not at the 10000 it asks for, with its reserved stack directly above. A front end that converts a floating
 * constant which does not fit the integer type writes what was left over to the object: part of a stack address for a
 * cast such as (char)1e10, an address inside the image for a static initialiser such as long g = 1e10. So both have to
 * lie where the original has them. The address was found by comparing those leftovers, not derived (docs/quirks.md).
 * Other passes have shown nothing and are left alone. build.sh lifts the front ends for the same address. */
#ifndef PASSLAYOUT_H
#define PASSLAYOUT_H
#include <stdint.h>
#include <string.h>

#define FRONT_END_BASE 0x5e000u

/* 0: the pass stays at its preferred address and uses the host's usual stack */
static inline uint32_t pass_base(const char *name) {
    return strcmp(name, "C13216") && strcmp(name, "C1XX3216") ? 0 : FRONT_END_BASE;
}
/* the stack pointer at entry of a moved pass: the top of the stack its header reserves, above the image */
static inline uint32_t pass_stack(uint32_t base, uint32_t image_size, uint32_t stack_reserve) {
    return base + image_size + stack_reserve;
}
#endif
