/* Trick: __pascal calling convention for Windows-style entry points.
 * Why: Windows 3.x and the 1990-1993 SDK exported functions with __pascal, so arguments are pushed left
 *      to right and the callee pops them. Programmers matched that convention in their own helpers.
 */
#include <stdio.h>

int __pascal pmax(int a, int b)
{
    return a > b ? a : b;
}

long __pascal pscale(long value, int factor)
{
    return value * factor;
}

int main(void)
{
    int m;
    long s;

    m = pmax(7, 12);
    s = pscale(100000L, m);
    printf("pascal %d %ld\n", m, s);
    return m;
}
