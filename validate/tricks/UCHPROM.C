/* Trick: unsigned char arithmetic that relies on integer promotion.
 * Why: pixel and palette code in 1990-1993 games added and compared unsigned char values directly.
 *      The promotion to int makes 200 + 100 exceed 255 before any narrowing, a trap the test catches.
 */
#include <stdio.h>

int main(int argc, char **argv)
{
    unsigned char a;
    unsigned char b;
    unsigned char c;
    int wide;

    (void)argv;
    a = (unsigned char)(200 + argc - 1);
    b = (unsigned char)(100 + argc - 1);
    c = a + b;
    wide = a + b;
    printf("c %u wide %d\n", (unsigned)c, wide);
    printf("cmp %d\n", (int)((a + b) > 255));
    a = (unsigned char)~a;
    printf("not %u\n", (unsigned)a);
    return c & 0x7F;
}
