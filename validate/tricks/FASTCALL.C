/* Trick: __fastcall arguments passed in registers.
 * Why: programmers building with /Gr (or the __fastcall keyword) passed the first two word arguments in
 *      registers to save stack traffic in inner loops of 16-bit games and utilities.
 */
#include <stdio.h>

int __near __fastcall addfast(int a, int b)
{
    return a + b;
}

long __near __fastcall mulfast(long a, int b)
{
    return a * (long)b;
}

int main(void)
{
    int i;
    long acc;

    acc = 0L;
    for (i = 0; i < 6; i++) {
        acc = mulfast(acc + addfast(i, i), 3);
    }
    printf("fast %ld\n", acc);
    return (int)(acc & 0x7F);
}
