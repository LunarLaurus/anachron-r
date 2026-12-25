#include "fixed.h"

/* Sine of 0..90 degrees scaled by 65536. Rounded values made once with a
   host script, so the table itself is not trusted to the compiler. */
static const long sin_tab[91] = {
    0L, 1144L, 2287L, 3430L, 4572L, 5712L,
    6850L, 7987L, 9121L, 10252L, 11380L, 12505L,
    13626L, 14742L, 15855L, 16962L, 18064L, 19161L,
    20252L, 21336L, 22415L, 23486L, 24550L, 25607L,
    26656L, 27697L, 28729L, 29753L, 30767L, 31772L,
    32768L, 33754L, 34729L, 35693L, 36647L, 37590L,
    38521L, 39441L, 40348L, 41243L, 42126L, 42995L,
    43852L, 44695L, 45525L, 46341L, 47143L, 47930L,
    48703L, 49461L, 50203L, 50931L, 51643L, 52339L,
    53020L, 53684L, 54332L, 54963L, 55578L, 56175L,
    56756L, 57319L, 57865L, 58393L, 58903L, 59396L,
    59870L, 60326L, 60764L, 61183L, 61584L, 61966L,
    62328L, 62672L, 62997L, 63303L, 63589L, 63856L,
    64104L, 64332L, 64540L, 64729L, 64898L, 65048L,
    65177L, 65287L, 65376L, 65446L, 65496L, 65526L,
    65536L
};

/* Multiply the magnitudes as 16-bit halves. Every partial product fits in
   an unsigned long, and the wrap of the top bits is defined behaviour. */
long fx_mul(long a, long b)
{
    unsigned long ua, ub, ah, al, bh, bl, r;
    int neg;

    neg = (a < 0L) != (b < 0L);
    ua = (a < 0L) ? (unsigned long)(-a) : (unsigned long)a;
    ub = (b < 0L) ? (unsigned long)(-b) : (unsigned long)b;
    ah = ua >> 16;
    al = ua & 0xffffUL;
    bh = ub >> 16;
    bl = ub & 0xffffUL;
    r = ((ah * bh) << 16) + ah * bl + al * bh + ((al * bl) >> 16);
    r &= 0xffffffffUL;
    return neg ? -(long)r : (long)r;
}

/* Restoring division: integer quotient first, then 16 fraction bits. The
   remainder stays below the divisor, so doubling it fits in 32 bits. */
long fx_div(long a, long b)
{
    unsigned long ua, ub, q, r, frac, res;
    int neg, i;

    if (b == 0L) {
        return 2147483647L;
    }
    neg = (a < 0L) != (b < 0L);
    ua = (a < 0L) ? (unsigned long)(-a) : (unsigned long)a;
    ub = (b < 0L) ? (unsigned long)(-b) : (unsigned long)b;
    q = ua / ub;
    r = ua % ub;
    frac = 0UL;
    for (i = 0; i < 16; i++) {
        r = r * 2UL;
        frac = frac << 1;
        if (r >= ub) {
            r -= ub;
            frac |= 1UL;
        }
    }
    res = ((q << 16) + frac) & 0xffffffffUL;
    return neg ? -(long)res : (long)res;
}

/* Reduce any integer angle to 0..359, then use the quarter-wave table. */
long fx_sin(int deg)
{
    int d;

    d = deg;
    while (d < 0) {
        d += 360;
    }
    d = d % 360;
    if (d <= 90) {
        return sin_tab[d];
    }
    if (d <= 180) {
        return sin_tab[180 - d];
    }
    if (d <= 270) {
        return -sin_tab[d - 180];
    }
    return -sin_tab[360 - d];
}

long fx_cos(int deg)
{
    return fx_sin(deg + 90);
}

/* Rotation by a whole number of degrees, using the 2x2 matrix form. */
void fx_rotate(long *x, long *y, int deg)
{
    long c, s, nx, ny;

    c = fx_cos(deg);
    s = fx_sin(deg);
    nx = fx_mul(*x, c) - fx_mul(*y, s);
    ny = fx_mul(*x, s) + fx_mul(*y, c);
    *x = nx;
    *y = ny;
}
