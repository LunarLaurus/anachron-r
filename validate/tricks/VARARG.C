/* Trick: a variable argument function that walks its arguments with va_arg.
 * Why: 1990-1993 logging and printf-style debugging helpers were written with <stdarg.h> so that a
 *      single routine could accept any number of ints and strings. The callee must know each argument size.
 */
#include <stdarg.h>
#include <stdio.h>

static int sumints(int count, ...)
{
    va_list ap;
    int i;
    int total;

    total = 0;
    va_start(ap, count);
    for (i = 0; i < count; i++) {
        total += va_arg(ap, int);
    }
    va_end(ap);
    return total;
}

static long longs(const char *tag, ...)
{
    va_list ap;
    long v;

    va_start(ap, tag);
    v = va_arg(ap, long);
    v += va_arg(ap, long);
    va_end(ap);
    printf("%s\n", tag);
    return v;
}

int main(void)
{
    int s;
    long l;

    s = sumints(4, 1, 2, 3, 4);
    l = longs("longs", 100000L, 23L);
    printf("varargs %d %ld\n", s, l);
    return s & 0x7F;
}
