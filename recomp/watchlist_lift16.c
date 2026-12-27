/* The 16-bit lifter leg of test_watchlist.py: nothing but the C that emit16.py produced, run on rt.h, until CS:IP reaches
 * the snippet's end. usage: watchlist_lift16 IMAGE ENTRY_IP STOP_IP */
#include <stdio.h>
#include <stdlib.h>
#include "rt.h"
int step16(CPU *c, uint16_t load);
#define LOAD 0x1000
int main(int argc, char **argv) {
    static CPU c; FILE *f; long n; uint16_t stop;
    if (argc != 4 || !(c.mem = calloc(0x120000, 1))) return 2;
    if (!(f = fopen(argv[1], "rb"))) return 2;
    if (!fread(c.mem + LOAD * 16, 1, 0x10000, f)) return 2;
    fclose(f);
    c.cs = c.ds = c.es = LOAD; c.ss = LOAD + 0x1000; c.sp = 0x1000; c.flags = 0x202;
    c.ip = (uint16_t)strtoul(argv[2], 0, 16); stop = (uint16_t)strtoul(argv[3], 0, 16);
    for (n = 0; !(c.cs == LOAD && c.ip == stop); n++)
        if (n > 100000 || !step16(&c, LOAD)) { printf("UNLIFTED %04x\n", c.ip); return 0; }
    return fwrite(c.mem + LOAD * 16 + 0x8000, 1, 256, stdout) == 256 ? 0 : 3;
}
