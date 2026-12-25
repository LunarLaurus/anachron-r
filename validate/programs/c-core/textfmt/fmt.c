#include <stdarg.h>
#include "fmt.h"

struct sink {
    char *buf;
    long cap;
    long len;
};

/* Counts every character, but only stores those that fit */
static void put(struct sink *s, int c)
{
    if (s->cap > 0 && s->len < s->cap - 1)
        s->buf[s->len] = (char)c;
    s->len++;
}

static void put_padding(struct sink *s, int count, int ch)
{
    while (count-- > 0)
        put(s, ch);
}

static void put_text(struct sink *s, const char *text, int width, int left)
{
    int n = 0;

    while (text[n] != '\0')
        n++;
    if (!left)
        put_padding(s, width - n, ' ');
    while (*text != '\0')
        put(s, *text++);
    if (left)
        put_padding(s, width - n, ' ');
}

/* Digits are produced least significant first into a scratch array, then
   copied out in reverse. The magnitude is unsigned long, so the most
   negative long does not need a special case. */
static void put_number(struct sink *s, unsigned long mag, int neg, int base,
                       int width, int left, int zero)
{
    static const char digits[] = "0123456789abcdef";
    char tmp[24];
    int n = 0, total, i;

    do {
        tmp[n++] = digits[mag % (unsigned long)base];
        mag /= (unsigned long)base;
    } while (mag != 0UL);
    total = n + (neg ? 1 : 0);
    if (!left && !zero)
        put_padding(s, width - total, ' ');
    if (neg)
        put(s, '-');
    if (!left && zero)
        put_padding(s, width - total, '0');
    for (i = n - 1; i >= 0; i--)
        put(s, tmp[i]);
    if (left)
        put_padding(s, width - total, ' ');
}

int xformat(char *buf, long cap, const char *fmt, ...)
{
    va_list ap;
    struct sink s;
    const char *p;
    int width, left, zero, is_long;
    long v;
    unsigned long u;

    s.buf = buf;
    s.cap = cap;
    s.len = 0;
    va_start(ap, fmt);
    for (p = fmt; *p != '\0'; p++) {
        if (*p != '%') {
            put(&s, *p);
            continue;
        }
        p++;
        left = 0;
        zero = 0;
        while (*p == '-' || *p == '0') {
            if (*p == '-')
                left = 1;
            else
                zero = 1;
            p++;
        }
        width = 0;
        while (*p >= '0' && *p <= '9') {
            width = width * 10 + (*p - '0');
            p++;
        }
        is_long = 0;
        if (*p == 'l') {
            is_long = 1;
            p++;
        }
        switch (*p) {
        case 'd':
            v = is_long ? va_arg(ap, long) : (long)va_arg(ap, int);
            u = v < 0 ? (unsigned long)(-(v + 1)) + 1UL : (unsigned long)v;
            put_number(&s, u, v < 0, 10, width, left, zero);
            break;
        case 'u':
            u = is_long ? va_arg(ap, unsigned long)
                        : (unsigned long)va_arg(ap, unsigned int);
            put_number(&s, u, 0, 10, width, left, zero);
            break;
        case 'x':
            u = is_long ? va_arg(ap, unsigned long)
                        : (unsigned long)va_arg(ap, unsigned int);
            put_number(&s, u, 0, 16, width, left, zero);
            break;
        case 's':
            put_text(&s, va_arg(ap, const char *), width, left);
            break;
        case 'c':
            put(&s, va_arg(ap, int));
            break;
        case '%':
            put(&s, '%');
            break;
        default:
            put(&s, '?');
            break;
        }
    }
    va_end(ap);
    if (cap > 0)
        buf[s.len < cap - 1 ? s.len : cap - 1] = '\0';
    return (int)s.len;
}
