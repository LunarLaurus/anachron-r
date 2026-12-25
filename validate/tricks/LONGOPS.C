/* Trick: 32-bit multiply, divide and shift through the run-time helpers.
 * Why: on a 16-bit 8086 every long operation calls a run-time helper (__aulmul, __aldiv, __aulshr). Game
 *      code of 1990-1993 used long arithmetic for fixed-point positions and timers, so those helpers were hot.
 */
#include <stdio.h>

int main(int argc, char **argv)
{
    long a;
    long b;
    unsigned long ua;
    unsigned long ub;
    long q;
    long r;

    (void)argv;
    a = 1234567L + (long)argc;
    b = -7654L - (long)argc;
    ua = 0xFFFF0000UL + (unsigned long)argc;
    ub = 65537UL + (unsigned long)argc;
    q = a * b;
    r = a / 97L;
    printf("mul %ld div %ld\n", q, r);
    printf("mod %ld\n", a % 1000L);
    printf("udiv %lu umod %lu\n", ua / ub, ua % ub);
    printf("shr %lu shl %ld\n", ua >> 9, a << 3);
    printf("sar %ld\n", b >> 4);
    return (int)(r & 0x7F);
}
