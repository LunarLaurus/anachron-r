/* corpus: 16.16 fixed point maths: multiply, divide, sine table and vector rotation
   exercises: 32-bit unsigned arithmetic built from 16-bit halves, table lookup with
              sign folding by quadrant, pointer out-parameters, divide by variable
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "fixed.h"

static int fails = 0;
static unsigned long rng_state = 12345UL;

/* Linear congruential generator in 32-bit unsigned arithmetic. The result
   is reduced by modulo so the sequence is the same on every int size. */
static long next_rand(long span)
{
    rng_state = (rng_state * 1103515245UL + 12345UL) & 0xffffffffUL;
    return (long)((rng_state >> 8) % (unsigned long)span);
}

static void expect(const char *what, long got, long want)
{
    if (got != want) {
        fails++;
    }
    printf("%-18s got %ld want %ld %s\n", what, got, want,
           (got == want) ? "ok" : "BAD");
}

/* A double has 53 bits, and every product here is below 2^40, so these
   references are exact. Truncation toward zero matches fx_mul and fx_div. */
static long ref_mul(long a, long b)
{
    double p;

    p = (double)a * (double)b / 65536.0;
    return (long)p;
}

static long ref_div(long a, long b)
{
    double q;

    q = (double)a * 65536.0 / (double)b;
    return (long)q;
}

static void random_tests(void)
{
    long i, a, b, m, mism_mul = 0, mism_div = 0;

    for (i = 0; i < 1000; i++) {
        a = next_rand(2097152L) - 1048576L;
        m = 65536L + next_rand(983041L);
        b = (next_rand(2L) == 0L) ? m : -m;
        if (fx_mul(a, b) != ref_mul(a, b)) {
            mism_mul++;
        }
        if (fx_div(a, b) != ref_div(a, b)) {
            mism_div++;
        }
    }
    printf("random mul mismatches %ld of 1000\n", mism_mul);
    printf("random div mismatches %ld of 1000\n", mism_div);
    if (mism_mul != 0L || mism_div != 0L) {
        fails++;
    }
}

static void sine_sweep(void)
{
    int d;
    long s, c, dev, worst = 0, sym_bad = 0;

    for (d = 0; d < 360; d++) {
        s = fx_sin(d);
        c = fx_cos(d);
        dev = fx_mul(s, s) + fx_mul(c, c) - FX_ONE;
        if (dev < 0L) {
            dev = -dev;
        }
        if (dev > worst) {
            worst = dev;
        }
        if (fx_sin(d) != -fx_sin(d + 180)) {
            sym_bad++;
        }
    }
    printf("sin^2+cos^2 worst deviation %ld (limit 8)\n", worst);
    printf("half-turn symmetry failures %ld\n", sym_bad);
    if (worst > 8L || sym_bad != 0L) {
        fails++;
    }
}

static void rotate_demo(void)
{
    long x, y;

    x = FX_ONE;
    y = 0L;
    fx_rotate(&x, &y, 30);
    printf("(1,0) rotated 30: x=%ld y=%ld\n", x, y);
    x = 3L * FX_ONE;
    y = 4L * FX_ONE;
    fx_rotate(&x, &y, 90);
    printf("(3,4) rotated 90: x=%ld y=%ld\n", x, y);
    expect("rot90 x", x, -4L * FX_ONE);
    expect("rot90 y", y, 3L * FX_ONE);
    x = FX_ONE;
    y = FX_ONE;
    fx_rotate(&x, &y, 45);
    expect("rot45 x", x, 0L);
    expect("rot45 y", y, 92682L);
}

int main(void)
{
    expect("mul 3*2", fx_mul(3L * FX_ONE, 2L * FX_ONE), 6L * FX_ONE);
    expect("mul -1.5*2", fx_mul(-98304L, 2L * FX_ONE), -3L * FX_ONE);
    expect("mul 0.5*0.25", fx_mul(32768L, 16384L), 8192L);
    expect("div 1/3", fx_div(FX_ONE, 3L * FX_ONE), 21845L);
    expect("div -10/4", fx_div(-10L * FX_ONE, 4L * FX_ONE), -163840L);
    expect("div 7/2", fx_div(7L * FX_ONE, 2L * FX_ONE), 229376L);
    expect("sin 30", fx_sin(30), 32768L);
    expect("sin 45", fx_sin(45), 46341L);
    expect("sin 90", fx_sin(90), FX_ONE);
    expect("sin 210", fx_sin(210), -32768L);
    expect("sin -90", fx_sin(-90), -FX_ONE);
    expect("sin 450", fx_sin(450), FX_ONE);
    expect("cos 60", fx_cos(60), 32768L);
    expect("cos 0", fx_cos(0), FX_ONE);
    expect("cos 180", fx_cos(180), -FX_ONE);
    rotate_demo();
    sine_sweep();
    random_tests();
    if (fails == 0) {
        printf("fixmath: all checks passed\n");
        return 0;
    }
    printf("fixmath: %d check(s) FAILED\n", fails);
    return 1;
}
