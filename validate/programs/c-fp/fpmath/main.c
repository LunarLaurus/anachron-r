/* corpus: floating point on the x87 path, double and float only
   exercises: double arithmetic in a running sum, Newton iteration for square roots, float to double and back,
   truncation of negative and positive values to integers, long to double, a comparison on a computed value,
   a loop of 1000 small additions
   printed with fixed digits only, so the 80-bit intermediates do not show in the output
   needs: c89
   bits: 16 32 */
#include <stdio.h>

static double table[8];

static double newton_sqrt(double x)
{
    double g = x > 1.0 ? x : 1.0;
    int i;

    for (i = 0; i < 30; i++)
        g = 0.5 * (g + x / g);
    return g;
}

int main(void)
{
    double sum = 0.0, acc = 0.0, r;
    float f;
    long n;
    int i;

    for (i = 0; i < 8; i++)
        table[i] = (double)(i * i) * 0.25 - 1.5;
    for (i = 0; i < 8; i++)
        sum += table[i] * table[i];
    printf("sum of squares %.4f\n", sum);

    printf("sqrt 2 %.4f\n", newton_sqrt(2.0));
    printf("sqrt 10 %.4f\n", newton_sqrt(10.0));
    r = newton_sqrt(2.0) * newton_sqrt(2.0);
    printf("square check %s\n", r > 1.99999 && r < 2.00001 ? "ok" : "off");

    f = 1.0F / 3.0F;
    printf("float third %.4f\n", (double)f);
    printf("float scaled %.2f\n", (double)f * 9.0);

    printf("trunc %ld %ld %ld\n", (long)(-7.9), (long)(7.9), (long)(-0.5));
    n = 123456789L;
    printf("long to double %.1f\n", (double)n * 0.5);

    printf("22/7 %.5f\n", 22.0 / 7.0);

    for (i = 0; i < 1000; i++)
        acc += 0.001;
    printf("thousandths %.3f\n", acc);
    printf("negative %.3f\n", -acc / 4.0);
    return 0;
}
