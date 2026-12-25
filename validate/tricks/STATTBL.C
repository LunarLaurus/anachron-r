/* Trick: static local lookup tables built once and reused.
 * Why: 1990-1993 code kept sine, colour and CRC tables as static locals inside the function that used them,
 *      so the data stayed out of the global namespace and was initialised by the compiler, not at run time.
 */
#include <stdio.h>

static int lookup(int index)
{
    static const int sinelike[8] = { 0, 70, 100, 70, 0, -70, -100, -70 };
    static int calls = 0;

    calls++;
    return sinelike[index & 7] + calls;
}

static unsigned int crcstep(unsigned char byte)
{
    static unsigned int crctable[4] = { 0x0000, 0x1021, 0x2042, 0x3063 };
    static char label[] = "crc";

    return (unsigned int)(crctable[byte & 3] ^ label[0]);
}

int main(void)
{
    int i;
    int total;
    unsigned int crc;

    total = 0;
    for (i = 0; i < 10; i++) {
        total += lookup(i);
    }
    crc = 0;
    for (i = 0; i < 10; i++) {
        crc ^= crcstep((unsigned char)i);
    }
    printf("table %d crc %04X\n", total, crc);
    return total & 0x7F;
}
