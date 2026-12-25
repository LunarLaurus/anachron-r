/* corpus: exact rational numbers over 31-bit longs, reduced by gcd, with a sticky overflow flag
   exercises: default arguments, static helpers over long, overflow guards before every multiplication, gcd cross-reduction, sign normalisation, a continued fraction, a harmonic sum
   needs: cxx-early
   bits: 16 32 */
#include <stdio.h>

/* Every intermediate is kept at or below this bound, so the results are the
   same whether long is 32 or 64 bits wide. */
#define LIM 2000000000L

static long absval(long x)
{
    return x < 0 ? -x : x;
}

static long gcd(long a, long b)
{
    long t;
    a = absval(a);
    b = absval(b);
    while (b != 0) {
        t = a % b;
        a = b;
        b = t;
    }
    return a;
}

/* a * b if the product stays within LIM; the test is made before the multiply */
static int mul_fits(long a, long b, long *out)
{
    if (a == 0 || b == 0) {
        *out = 0L;
        return 1;
    }
    if (absval(a) > LIM / absval(b))
        return 0;
    *out = a * b;
    return 1;
}

static int add_fits(long a, long b, long *out)
{
    if ((b > 0 && a > LIM - b) || (b < 0 && a < -LIM - b))
        return 0;
    *out = a + b;
    return 1;
}

class Rat {
    long num;
    long den;
    int bad;
    void norm();
public:
    Rat(long n = 0, long d = 1) : num(n), den(d), bad(0) { norm(); }
    Rat operator+(const Rat &o) const;
    Rat operator*(const Rat &o) const;
    Rat operator/(const Rat &o) const { return *this * Rat(o.den, o.num); }
    int less(const Rat &o) const;
    long numer() const { return num; }
    long denom() const { return den; }
    int overflowed() const { return bad; }
};

/* Denominator positive, lowest terms; zero denominators and oversized values set bad. */
void Rat::norm()
{
    long g;
    if (den == 0) {
        bad = 1;
        den = 1;
        return;
    }
    if (den < 0) {
        num = -num;
        den = -den;
    }
    if (num == 0) {
        den = 1;
        return;
    }
    g = gcd(num, den);
    num /= g;
    den /= g;
    if (absval(num) > LIM || den > LIM)
        bad = 1;
}

Rat Rat::operator+(const Rat &o) const
{
    /* the common factor is divided out before scaling, which keeps the numbers small */
    long g = gcd(den, o.den);
    long a;
    long b;
    long n;
    long d;
    Rat r;
    if (!mul_fits(num, o.den / g, &a) || !mul_fits(o.num, den / g, &b) ||
        !add_fits(a, b, &n) || !mul_fits(den / g, o.den, &d))
        r.bad = 1;
    else
        r = Rat(n, d);
    r.bad |= bad | o.bad;
    return r;
}

Rat Rat::operator*(const Rat &o) const
{
    /* cross-cancel first, so the product is already in lowest terms */
    long g1 = gcd(num, o.den);
    long g2 = gcd(o.num, den);
    long n;
    long d;
    Rat r;
    if (!mul_fits(num / g1, o.num / g2, &n) || !mul_fits(den / g2, o.den / g1, &d))
        r.bad = 1;
    else
        r = Rat(n, d);
    r.bad |= bad | o.bad;
    return r;
}

int Rat::less(const Rat &o) const
{
    long a;
    long b;
    if (!mul_fits(num, o.den, &a) || !mul_fits(o.num, den, &b))
        return 0;
    return a < b;
}

/* Terms of the continued fraction of n/d, for positive n and d; returns how many there are. */
static int cf_terms(long n, long d, long *out)
{
    long r;
    int count = 0;
    while (d != 0) {
        out[count++] = n / d;
        r = n % d;
        n = d;
        d = r;
    }
    return count;
}

static int fails;

static void check(const char *what, long got, long want)
{
    printf("%-18s %ld (want %ld)%s\n", what, got, want, got == want ? "" : "  BAD");
    if (got != want)
        fails++;
}

static void show(const char *what, const Rat &r)
{
    printf("%-18s %ld/%ld\n", what, (long)r.numer(), (long)r.denom());
}

int main()
{
    Rat h(0);
    Rat x(3, 4);
    Rat y(8, 9);
    Rat p;
    Rat q;
    long terms[8];
    int count;
    int k;

    for (k = 1; k <= 12; k++)
        h = h + Rat(1, k);
    show("H12", h);
    printf("decimal            %.6f\n", (double)h.numer() / (double)h.denom());
    check("H12 numerator", h.numer(), 86021L);
    check("H12 denominator", h.denom(), 27720L);

    p = x * y;
    show("3/4 * 8/9", p);
    check("product numerator", p.numer(), 2L);
    check("product denominator", p.denom(), 3L);

    q = Rat(1, 3) + Rat(1, 6);
    show("1/3 + 1/6", q);
    check("sum numerator", q.numer(), 1L);
    check("sum denominator", q.denom(), 2L);

    q = Rat(5, 2) / Rat(-5, 4);
    show("5/2 / -5/4", q);
    check("quotient numerator", q.numer(), -2L);
    check("quotient denominator", q.denom(), 1L);

    check("1/3 < 1/2", Rat(1, 3).less(Rat(1, 2)), 1L);
    check("7/8 < 13/16", Rat(7, 8).less(Rat(13, 16)), 0L);

    check("1e9 fits", (Rat(1000000, 1) * Rat(1000, 1)).overflowed(), 0L);
    check("1e12 overflows", (Rat(1000000, 1) * Rat(1000000, 1)).overflowed(), 1L);
    check("divide by zero", (Rat(1, 2) / Rat(0, 5)).overflowed(), 1L);

    count = cf_terms(355, 113, terms);
    check("cf term count", count, 3L);
    check("cf term 0", terms[0], 3L);
    check("cf term 1", terms[1], 7L);
    check("cf term 2", terms[2], 16L);
    printf("failures: %d\n", fails);
    return fails ? 1 : 0;
}
