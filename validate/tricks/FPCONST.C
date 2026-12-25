/* Trick: floating point with a choice of /FPi (inline 8087 code) or /FPc (emulated run-time library).
 * Why: 1990-1993 maths code chose /FPi for speed on an 80387 and /FPc for machines without a coprocessor.
 *      Both models must produce the same constant values and rounding, and the float helpers are exercised here.
 */
#include <stdio.h>
#include <math.h>

static double scale = 0.0625;
static float level = 3.25F;

int main(void)
{
    double x;
    float y;
    int n;

    x = 1.0 / 3.0;
    y = level * 1.5F;
    x = x * scale + 2.5;
    n = (int)(x * 100.0);
    printf("x %d y %d\n", n, (int)(y * 100.0F));
    printf("sqrt %d\n", (int)(sqrt(2.0) * 1000.0));
    printf("neg %d\n", (int)(-x * 10.0));
    return n & 0x7F;
}
