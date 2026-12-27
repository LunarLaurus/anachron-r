/* corpus: long and unsigned long arithmetic, including values past 16 bits
   exercises: long multiply and divide with no overflow, shifts of unsigned long, wrap-around of unsigned long,
   comparisons across the 16-bit boundary, gcd, factorials and Fibonacci numbers, printing in hex and decimal
   avoids: division, remainder or right shift of negative operands (implementation-defined in C89)
   needs: c89
   bits: 16 32 */
#include <stdio.h>

static long gcd(long a, long b)
{
    while (b != 0L) {
        long t = a % b;
        a = b;
        b = t;
    }
    return a;
}

static long fact(int n)
{
    long r = 1L;
    while (n > 1) r *= (long)n--;
    return r;
}

static long fib(int n)
{
    long a = 0L, b = 1L, t;
    while (n-- > 0) { t = a + b; a = b; b = t; }
    return a;
}

int main(void)
{
    long a = 123456L, b = 789L;
    unsigned long u = 0xFFFFFFFFUL, w = 1UL << 31;
    unsigned long prod;
    int i;

    printf("mul %ld\n", a * b);
    printf("div %ld rem %ld\n", a / b, a % b);
    printf("gcd %ld\n", gcd(1071000L, 462000L));
    printf("fact 12 %ld\n", fact(12));
    printf("fib 40 %ld\n", fib(40));
    printf("fib 30 %ld\n", fib(30));
    printf("u wraps %lu\n", u + 1UL);
    printf("u hex %lX\n", u);
    printf("u shift %lx %lx\n", w, w >> 28);

    prod = 1UL;
    for (i = 0; i < 20; i++) {
        prod = prod * 3UL + (unsigned long)i;
    }
    printf("lcg %lu\n", prod);

    if (a > 65535L && b < 65536L) printf("cross 16-bit ok\n");
    if (w > 0x7FFFFFFFUL) printf("unsigned compare ok\n");
    printf("hex %08lx\n", 0xDEADBEEFUL);
    return 0;
}
