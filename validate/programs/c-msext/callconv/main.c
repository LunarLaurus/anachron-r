/* corpus: calling conventions named with Microsoft keywords
   exercises: _cdecl and _pascal functions, a _pascal function called through a pointer, a _cdecl function with a
   variable argument list passed by address, an argument list in reverse order
   needs: c89-msext
   bits: 16 */
#include <stdio.h>
#include <stdarg.h>

static int _cdecl cdecl_sum(int a, int b, int c)
{
    return a * 100 + b * 10 + c;
}

static int _pascal pascal_sub(long a, long b)
{
    return (int)(a - b);
}

static long _cdecl first_of(int count, ...)
{
    va_list ap;
    long v;

    va_start(ap, count);
    v = va_arg(ap, long);
    va_end(ap);
    return v + count;
}

static long _pascal wide_mul(long a, long b, long c)
{
    return a * b * c;
}

int main(void)
{
    int (_pascal *fp)(long, long);
    long (_pascal *wp)(long, long, long);

    printf("cdecl %d\n", cdecl_sum(1, 2, 3));
    printf("pascal %d\n", pascal_sub(100L, 58L));

    fp = pascal_sub;
    printf("through pointer %d\n", fp(9L, 4L));

    wp = wide_mul;
    printf("wide %ld\n", wp(3L, 4L, 5L));

    printf("first_of %ld\n", first_of(4, 40L, 1L, 2L, 3L));
    return 0;
}
