/* corpus: calling conventions in plain C89
   exercises: eight long arguments, recursion with several parameters, a structure returned by value, pointers to
   functions in a table, a variable argument list summed with stdarg, a callback passed as a parameter
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include <stdarg.h>

struct pair {
    long lo;
    long hi;
};

static long sum8(long a, long b, long c, long d, long e, long f, long g, long h)
{
    return a + 2L * b + 3L * c + 4L * d + 5L * e + 6L * f + 7L * g + 8L * h;
}

static long ack(long m, long n)
{
    if (m == 0L) return n + 1L;
    if (n == 0L) return ack(m - 1L, 1L);
    return ack(m - 1L, ack(m, n - 1L));
}

static struct pair make_pair(long x, long y)
{
    struct pair p;
    p.lo = x * 10L + y;
    p.hi = y * 10L + x;
    return p;
}

static long add2(long a, long b) { return a + b; }
static long sub2(long a, long b) { return a - b; }
static long mul2(long a, long b) { return a * b; }

static long varsum(int count, ...)
{
    va_list ap;
    long total = 0L;
    int i;

    va_start(ap, count);
    for (i = 0; i < count; i++)
        total += va_arg(ap, long);
    va_end(ap);
    return total;
}

static long apply_all(long (*fn)(long, long), long *xs, int n)
{
    long acc = xs[0];
    int i;

    for (i = 1; i < n; i++)
        acc = fn(acc, xs[i]);
    return acc;
}

int main(void)
{
    static long (*ops[3])(long, long);
    long xs[5];
    struct pair p;
    int i;

    ops[0] = add2;
    ops[1] = sub2;
    ops[2] = mul2;

    printf("sum8 %ld\n", sum8(1L, 2L, 3L, 4L, 5L, 6L, 7L, 8L));
    printf("sum8 neg %ld\n", sum8(-1L, 0L, 0L, 0L, 0L, 0L, 0L, 1000L));
    printf("ack 2 3 %ld\n", ack(2L, 3L));
    p = make_pair(4L, 7L);
    printf("pair %ld %ld\n", p.lo, p.hi);
    printf("varsum %ld\n", varsum(5, 10L, 20L, 30L, 40L, 50L));
    for (i = 0; i < 5; i++) xs[i] = (long)(i + 2);
    for (i = 0; i < 3; i++)
        printf("fold %d = %ld\n", i, apply_all(ops[i], xs, 5));
    return 0;
}
