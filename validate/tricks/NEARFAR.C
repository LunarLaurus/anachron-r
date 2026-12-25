/* Trick: near and far calls and function pointers in one program.
 * Why: a 1990-1993 medium or large model program mixed near calls inside a segment with far calls across
 *      segments. Programmers spelled the call kind on prototypes and function pointer types to pick the right one.
 */
#include <stdio.h>

int __near nearadd(int a, int b);
int __far faradd(int a, int b);

int __near nearadd(int a, int b)
{
    return a + b;
}

int __far faradd(int a, int b)
{
    return nearadd(a, b) * 2;
}

int main(void)
{
    int (__far *fp)(int, int);
    int (__near *np)(int, int);
    int r;

    fp = faradd;
    np = nearadd;
    r = fp(3, 4);
    r += np(5, 6);
    printf("calls %d\n", r);
    return r & 0x7F;
}
