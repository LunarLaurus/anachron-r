#ifndef BIG_H
#define BIG_H

/* Unsigned big integers in base 10000, little endian limbs. Limbs are
   long so the products in the multiply stay within 32 bits. The caller
   keeps results below BIG_MAXL limbs (480 decimal digits). */

#define BIG_BASE 10000L
#define BIG_MAXL 120

struct big {
    int len;                    /* number of limbs in use, 0 for zero */
    long d[BIG_MAXL];
};

void big_set(struct big *a, long v);
void big_trim(struct big *a);
int big_cmp(const struct big *a, const struct big *b);

/* r may be the same object as a or b */
void big_add(struct big *r, const struct big *a, const struct big *b);

/* a = a - b, which requires a >= b */
void big_sub(struct big *a, const struct big *b);

/* r may be the same object as a. m must be below 100000. */
void big_mul_small(struct big *r, const struct big *a, long m);

/* r must differ from a and b */
void big_mul(struct big *r, const struct big *a, const struct big *b);

/* q = a / b and r = a % b, with b nonzero. q and r must differ from a, b. */
void big_divmod(struct big *q, struct big *r,
                const struct big *a, const struct big *b);

/* Writes the decimal form into buf (cap bytes). Returns the digit count. */
int big_to_string(const struct big *a, char *buf, int cap);

long big_digit_sum(const struct big *a);

#endif
