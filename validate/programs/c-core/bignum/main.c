/* corpus: arbitrary precision unsigned arithmetic in base 10000 with long division
   exercises: long products with per-step carry, division by binary search on
   each quotient limb, zero padded formatting with sprintf, struct copies and
   struct returns through pointers, loops running down from the top limb,
   subtraction with borrow, factorial and power loops
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include <string.h>
#include "big.h"

/* These live at file scope: a struct big is about 480 bytes, so a few of
   them in one frame would break the stack budget. */
static struct big fa, fb, fc, pa, q, r, a, b, t, t2;
static char textbuf[4 * BIG_MAXL + 8];
static int fails = 0;

static void factorial(struct big *out, int n)
{
    int i;

    big_set(out, 1L);
    for (i = 2; i <= n; i++)
        big_mul_small(out, out, (long)i);
}

static void power_of(struct big *out, long base, int e)
{
    int i;

    big_set(out, 1L);
    for (i = 0; i < e; i++)
        big_mul_small(out, out, base);
}

static void show(const char *label, const struct big *v, const char *want)
{
    big_to_string(v, textbuf, (int)sizeof textbuf);
    printf("%-18s %s\n", label, textbuf);
    if (want != NULL && strcmp(textbuf, want) != 0) {
        printf("  FAIL, wanted %s\n", want);
        fails++;
    }
}

int main(void)
{
    int digits;
    long sum;

    factorial(&fa, 20);
    show("20!", &fa, "2432902008176640000");
    factorial(&fa, 25);
    show("25!", &fa, "15511210043330985984000000");
    factorial(&fa, 30);
    show("30!", &fa, "265252859812191058636308480000000");
    factorial(&fa, 50);
    show("50!", &fa, "30414093201713378043612608166064768844377641568960512000000000000");

    factorial(&fc, 100);
    digits = big_to_string(&fc, textbuf, (int)sizeof textbuf);
    sum = big_digit_sum(&fc);
    printf("100! has %d digits, digit sum %ld\n", digits, sum);
    if (digits != 158 || sum != 648L) {
        printf("  FAIL, wanted 158 digits and digit sum 648\n");
        fails++;
    }

    power_of(&pa, 2L, 100);
    show("2^100", &pa, "1267650600228229401496703205376");

    power_of(&pa, 2L, 1000);
    sum = big_digit_sum(&pa);
    printf("2^1000 digit sum %ld\n", sum);
    if (sum != 1366L) {
        printf("  FAIL, wanted 1366\n");
        fails++;
    }

    /* 100! / 98! is 100 * 99, with nothing left over */
    factorial(&fb, 98);
    big_divmod(&q, &r, &fc, &fb);
    show("100!/98! quotient", &q, "9900");
    show("100!/98! remainder", &r, "0");

    /* 2^200 / 3^50, checked with the identity q * b + r = a */
    power_of(&a, 2L, 200);
    power_of(&b, 3L, 50);
    big_divmod(&q, &r, &a, &b);
    show("2^200 / 3^50 q", &q, "2238393297946874000179418290327143433");
    show("2^200 / 3^50 r", &r, "249667313308346329176559");
    big_mul(&t, &q, &b);
    big_add(&t, &t, &r);
    if (big_cmp(&t, &a) != 0) {
        printf("  FAIL, q * b + r differs from a\n");
        fails++;
    }

    /* 60! / (10^20 + 39) */
    factorial(&a, 60);
    power_of(&b, 10000L, 5);
    big_set(&t2, 39L);
    big_add(&b, &b, &t2);
    big_divmod(&q, &r, &a, &b);
    show("60!/(10^20+39) q", &q, "83209871127413901410311562092542222257520216847520992844059892");
    show("60!/(10^20+39) r", &r, "39356281279081664212");
    big_mul(&t, &q, &b);
    big_add(&t, &t, &r);
    if (big_cmp(&t, &a) != 0) {
        printf("  FAIL, q * b + r differs from a\n");
        fails++;
    }

    /* Fibonacci by struct assignment: F(300) */
    {
        int i;

        big_set(&a, 0L);
        big_set(&b, 1L);
        for (i = 0; i < 300; i++) {
            big_add(&t, &a, &b);
            a = b;
            b = t;
        }
    }
    show("F(300)", &a, "222232244629420445529739893461909967206666939096499764990979600");

    printf("%d failures\n", fails);
    return fails ? 1 : 0;
}
