/* What GlobalMemoryStatus says (32-bit Windows): LINK sizes its caches from it, so the reference run is given the
   same amount of physical memory ("reference_ram_mb" in a spec). */
#include <stdint.h>
static const uint32_t memory_status[8] = {32, 50, 0x4000000, 0x2000000, 0x8000000, 0x4000000, 0x7ffe0000, 0x70000000};
