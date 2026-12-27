/* The lifter leg of test_watchlist.py: nothing but the C that gen32.lift() produced, run on rt32.h. There is no
 * interpreter here, so an instruction that was not lifted ends the run and is reported. usage: watchlist_lift IMAGE ENTRY */
#include <stdio.h>
#include <stdlib.h>
#include "rt32.h"
int step(CPU *c);
#define SENTINEL 0x1234u
int main(int argc, char **argv) {
    static CPU c; FILE *f; long n;
    if (argc != 3 || !(c.mem = calloc((size_t)MASK + 4097, 1))) return 2;
    if (!(f = fopen(argv[1], "rb"))) return 2;
    if (!fread(c.mem + 0x400000, 1, 0x20000, f)) return 2;
    fclose(f);
    c.g.r[4] = 0x500000; push32(&c, SENTINEL); c.eip = (uint32_t)strtoul(argv[2], 0, 16); c.flags = 0x202;
    for (n = 0; c.eip != SENTINEL; n++) {
        c.nw = 0;
        if (n > 100000 || !step(&c)) { printf("UNLIFTED %08x\n", (unsigned)c.eip); return 0; }
    }
    return fwrite(c.mem + 0x411000, 1, 256, stdout) == 256 ? 0 : 3;
}
