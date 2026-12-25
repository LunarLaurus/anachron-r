#include <stdio.h>
#include <string.h>
#include "big.h"

/* scratch for big_divmod, kept static so no function holds a large frame */
static struct big div_t1;

void big_trim(struct big *a)
{
    while (a->len > 0 && a->d[a->len - 1] == 0)
        a->len--;
}

void big_set(struct big *a, long v)
{
    a->len = 0;
    while (v > 0) {
        a->d[a->len++] = v % BIG_BASE;
        v /= BIG_BASE;
    }
}

int big_cmp(const struct big *a, const struct big *b)
{
    int i;

    if (a->len != b->len)
        return a->len < b->len ? -1 : 1;
    for (i = a->len - 1; i >= 0; i--) {
        if (a->d[i] != b->d[i])
            return a->d[i] < b->d[i] ? -1 : 1;
    }
    return 0;
}

void big_add(struct big *r, const struct big *a, const struct big *b)
{
    long carry = 0, t;
    int i, n = a->len > b->len ? a->len : b->len;

    /* reads a and b at index i before writing r at index i, so r may alias */
    for (i = 0; i < n; i++) {
        t = (i < a->len ? a->d[i] : 0L) + (i < b->len ? b->d[i] : 0L) + carry;
        carry = t / BIG_BASE;
        r->d[i] = t % BIG_BASE;
    }
    if (carry > 0) {
        r->d[n] = carry;
        n++;
    }
    r->len = n;
    big_trim(r);
}

void big_sub(struct big *a, const struct big *b)
{
    long borrow = 0, t;
    int i;

    for (i = 0; i < a->len; i++) {
        t = a->d[i] - (i < b->len ? b->d[i] : 0L) - borrow;
        if (t < 0) {
            t += BIG_BASE;
            borrow = 1;
        } else {
            borrow = 0;
        }
        a->d[i] = t;
    }
    big_trim(a);
}

void big_mul_small(struct big *r, const struct big *a, long m)
{
    long carry = 0, t;
    int i, n = a->len;

    for (i = 0; i < n; i++) {
        t = a->d[i] * m + carry;
        carry = t / BIG_BASE;
        r->d[i] = t % BIG_BASE;
    }
    while (carry > 0) {
        r->d[n++] = carry % BIG_BASE;
        carry /= BIG_BASE;
    }
    r->len = n;
    big_trim(r);
}

/* Schoolbook product. The carry is pushed out at every step, so no
   partial sum can grow past one limb product plus one limb. */
void big_mul(struct big *r, const struct big *a, const struct big *b)
{
    long carry, t;
    int i, j, n = a->len + b->len;

    for (i = 0; i < n; i++)
        r->d[i] = 0L;
    for (i = 0; i < a->len; i++) {
        carry = 0;
        for (j = 0; j < b->len; j++) {
            t = r->d[i + j] + a->d[i] * b->d[j] + carry;
            carry = t / BIG_BASE;
            r->d[i + j] = t % BIG_BASE;
        }
        for (j = i + b->len; carry > 0; j++) {
            t = r->d[j] + carry;
            carry = t / BIG_BASE;
            r->d[j] = t % BIG_BASE;
        }
    }
    r->len = n;
    big_trim(r);
}

/* Shifts r up one limb and puts digit in the bottom place */
static void push_limb(struct big *r, long digit)
{
    int k;

    if (r->len > 0) {
        for (k = r->len; k > 0; k--)
            r->d[k] = r->d[k - 1];
        r->len++;
    } else {
        r->len = 1;
    }
    r->d[0] = digit;
    big_trim(r);
}

/* Long division one limb at a time. Each quotient limb is found by a
   binary search on the range 0 to 9999, which keeps the work small. */
void big_divmod(struct big *q, struct big *r,
                const struct big *a, const struct big *b)
{
    long lo, hi, mid;
    int i;

    big_set(r, 0);
    for (i = 0; i < BIG_MAXL; i++)
        q->d[i] = 0L;
    for (i = a->len - 1; i >= 0; i--) {
        push_limb(r, a->d[i]);
        lo = 0L;
        hi = BIG_BASE - 1;
        while (lo < hi) {
            mid = (lo + hi + 1) / 2;
            big_mul_small(&div_t1, b, mid);
            if (big_cmp(&div_t1, r) <= 0)
                lo = mid;
            else
                hi = mid - 1;
        }
        q->d[i] = lo;
        big_mul_small(&div_t1, b, lo);
        big_sub(r, &div_t1);
    }
    q->len = a->len;
    big_trim(q);
}

/* Four digit limbs are printed with zero padding; the top limb is not */
int big_to_string(const struct big *a, char *buf, int cap)
{
    char part[8];
    int i, used = 0, plen;

    if (a->len == 0) {
        if (cap < 2)
            return 0;
        buf[0] = '0';
        buf[1] = '\0';
        return 1;
    }
    sprintf(part, "%ld", a->d[a->len - 1]);
    plen = (int)strlen(part);
    if (plen + 1 > cap)
        return 0;
    strcpy(buf, part);
    used = plen;
    for (i = a->len - 2; i >= 0; i--) {
        if (used + 5 > cap)
            return 0;
        sprintf(part, "%04ld", a->d[i]);
        strcpy(buf + used, part);
        used += 4;
    }
    return used;
}

long big_digit_sum(const struct big *a)
{
    long sum = 0, v;
    int i;

    for (i = 0; i < a->len; i++) {
        v = a->d[i];
        while (v > 0) {
            sum += v % 10L;
            v /= 10L;
        }
    }
    return sum;
}
