/* Trick: signed char promotion and sign extension traps.
 * Why: programmers read signed bytes from sprite and sound data and compared them with int values. A char
 *      of value 0xF0 promotes to a negative int, so comparisons against 240 quietly fail.
 */
#include <stdio.h>

int main(int argc, char **argv)
{
    signed char s;
    unsigned char u;
    int widened;

    (void)argv;
    u = (unsigned char)(0xF0 + argc - 1);
    s = (signed char)u;
    widened = s;
    printf("signed %d widened %d\n", (int)s, widened);
    printf("cmp240 %d\n", (int)(s == 240));
    printf("shift %d\n", (int)(s >> 2));
    s = (signed char)(-argc);
    printf("unsigned view %u\n", (unsigned)(unsigned char)s);
    return widened & 0x7F;
}
