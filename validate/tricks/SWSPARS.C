/* Trick: sparse switch on scattered key codes.
 * Why: keyboard and BIOS scan-code handlers in DOS programs switched on widely spaced values such as
 *      0x1C0D or 0x4800. Sparse labels cannot use a jump table, so the compiler emits a compare chain or search.
 */
#include <stdio.h>

static int keyname(unsigned int code)
{
    switch (code) {
    case 0x001B: return 1;
    case 0x000D: return 2;
    case 0x0920: return 3;
    case 0x1C0D: return 4;
    case 0x4800: return 5;
    case 0x4B00: return 6;
    case 0x4D00: return 7;
    case 0x5000: return 8;
    case 0xFFFF: return 9;
    default: return 0;
    }
}

int main(void)
{
    unsigned int codes[6];
    int i;
    int total;

    codes[0] = 0x001B;
    codes[1] = 0x1C0D;
    codes[2] = 0x4B00;
    codes[3] = 0x1234;
    codes[4] = 0xFFFF;
    codes[5] = 0x5000;
    total = 0;
    for (i = 0; i < 6; i++) {
        total += keyname(codes[i]) * (i + 1);
    }
    printf("sparse %d\n", total);
    return total & 0x7F;
}
