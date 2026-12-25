/* Trick: explicit __cdecl prototypes in a mixed-convention program.
 * Why: a 1990-1993 program mixed __pascal Windows exports with __cdecl C helpers. Prototypes spelled out
 *      the convention so the caller and callee always agreed on argument order and stack cleanup.
 */
#include <stdio.h>

int __cdecl cadd(int a, int b);
int __pascal padd(int a, int b);

int __cdecl cadd(int a, int b)
{
    return a + b;
}

int __pascal padd(int a, int b)
{
    return a - b;
}

int main(void)
{
    int x;

    x = cadd(20, 22);
    x += padd(50, 8);
    printf("cdecl %d\n", x);
    return x & 0x7F;
}
