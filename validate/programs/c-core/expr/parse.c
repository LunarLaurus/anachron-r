/* Recursive descent evaluator for integer expressions.
   Values live in long and every operation is checked against LIMIT, so
   the arithmetic never needs more than 32 bits, whatever int is. */
#include <stdio.h>
#include <string.h>
#include "parse.h"

#define LIMIT 1000000000L
#define MAXEXP 64

enum tok {
    T_END, T_NUM, T_ADD, T_SUB, T_MUL, T_DIV, T_MOD, T_POW,
    T_LP, T_RP, T_BAD
};

struct parser {
    const char *src;
    int pos;        /* index of the next unread character */
    int tokstart;   /* where the current token begins, for error reports */
    enum tok cur;
    long num;       /* value of the current number token */
    int err;
    int errpos;
};

static const char *const errnames[] = {
    "ok", "syntax error", "divide by zero", "overflow",
    "domain error", "too long"
};

/* Only the first error is kept; later ones are fallout from it. */
static void fail(struct parser *p, int code)
{
    if (p->err == EXPR_OK) {
        p->err = code;
        p->errpos = p->tokstart;
    }
}

static void next_tok(struct parser *p)
{
    const char *s;
    long v;

    while (p->src[p->pos] == ' ')
        p->pos++;
    p->tokstart = p->pos;
    s = p->src + p->pos;
    switch (*s) {
    case '\0':
        p->cur = T_END;
        return;
    case '+': p->cur = T_ADD; break;
    case '-': p->cur = T_SUB; break;
    case '*': p->cur = T_MUL; break;
    case '/': p->cur = T_DIV; break;
    case '%': p->cur = T_MOD; break;
    case '^': p->cur = T_POW; break;
    case '(': p->cur = T_LP; break;
    case ')': p->cur = T_RP; break;
    default:
        if (*s >= '0' && *s <= '9') {
            v = 0;
            while (*s >= '0' && *s <= '9') {
                /* saturate instead of overflowing while scanning */
                if (v > LIMIT / 10)
                    v = LIMIT + 1;
                else
                    v = v * 10 + (*s - '0');
                s++;
            }
            if (v > LIMIT)
                fail(p, EXPR_OVERFLOW);
            p->num = v;
            p->cur = T_NUM;
            p->pos = (int)(s - p->src);
            return;
        }
        p->cur = T_BAD;
        break;
    }
    p->pos = p->pos + 1;
}

static long checked_add(struct parser *p, long a, long b)
{
    long r = a + b;

    /* both inputs are within LIMIT, so the sum cannot wrap a 32-bit long */
    if (r > LIMIT || r < -LIMIT) {
        fail(p, EXPR_OVERFLOW);
        return 0;
    }
    return r;
}

static long checked_mul(struct parser *p, long a, long b)
{
    long aa = a < 0 ? -a : a;
    long bb = b < 0 ? -b : b;

    if (aa != 0 && bb > LIMIT / aa) {
        fail(p, EXPR_OVERFLOW);
        return 0;
    }
    return a * b;
}

/* Division and modulo are only defined here for non-negative operands,
   because the sign of a negative quotient is implementation defined. */
static long checked_div(struct parser *p, long a, long b, int want_mod)
{
    if (b == 0) {
        fail(p, EXPR_DIVZERO);
        return 0;
    }
    if (a < 0 || b < 0) {
        fail(p, EXPR_DOMAIN);
        return 0;
    }
    return want_mod ? a % b : a / b;
}

static long parse_sum(struct parser *p);

static long parse_primary(struct parser *p)
{
    long v = 0;

    if (p->cur == T_NUM) {
        v = p->num;
        next_tok(p);
    } else if (p->cur == T_LP) {
        next_tok(p);
        v = parse_sum(p);
        if (p->cur != T_RP)
            fail(p, EXPR_SYNTAX);
        else
            next_tok(p);
    } else {
        fail(p, EXPR_SYNTAX);
    }
    return v;
}

/* Power binds tighter than unary minus, so -2^2 is -4. The exponent
   is right associative: 2^3^2 is 2^9. */
static long parse_power(struct parser *p)
{
    long base = parse_primary(p);
    long e, r;
    int i;

    if (p->err != EXPR_OK || p->cur != T_POW)
        return base;
    next_tok(p);
    e = parse_power(p);
    if (p->err != EXPR_OK)
        return 0;
    if (e < 0 || e > MAXEXP) {
        fail(p, EXPR_DOMAIN);
        return 0;
    }
    r = 1;
    for (i = 0; i < (int)e; i++) {
        r = checked_mul(p, r, base);
        if (p->err != EXPR_OK)
            return 0;
    }
    return r;
}

static long parse_unary(struct parser *p)
{
    if (p->cur == T_SUB) {
        next_tok(p);
        return -parse_unary(p);
    }
    return parse_power(p);
}

static long parse_term(struct parser *p)
{
    long v = parse_unary(p);

    while (p->err == EXPR_OK &&
           (p->cur == T_MUL || p->cur == T_DIV || p->cur == T_MOD)) {
        enum tok op = p->cur;
        long rhs;

        next_tok(p);
        rhs = parse_unary(p);
        if (p->err != EXPR_OK)
            break;
        switch (op) {
        case T_MUL:
            v = checked_mul(p, v, rhs);
            break;
        case T_DIV:
            v = checked_div(p, v, rhs, 0);
            break;
        default:
            v = checked_div(p, v, rhs, 1);
            break;
        }
    }
    return v;
}

static long parse_sum(struct parser *p)
{
    long v = parse_term(p);

    while (p->err == EXPR_OK && (p->cur == T_ADD || p->cur == T_SUB)) {
        enum tok op = p->cur;
        long rhs;

        next_tok(p);
        rhs = parse_term(p);
        if (p->err != EXPR_OK)
            break;
        if (op == T_ADD)
            v = checked_add(p, v, rhs);
        else
            v = checked_add(p, v, -rhs);
    }
    return v;
}

int expr_eval(const char *text, long *result, int *errpos)
{
    struct parser p;
    long v;

    if (strlen(text) > EXPR_MAXLEN)
        return EXPR_TOOLONG;
    p.src = text;
    p.pos = 0;
    p.tokstart = 0;
    p.cur = T_END;
    p.num = 0;
    p.err = EXPR_OK;
    p.errpos = 0;
    next_tok(&p);
    v = parse_sum(&p);
    if (p.err == EXPR_OK && p.cur != T_END)
        fail(&p, EXPR_SYNTAX);
    if (p.err != EXPR_OK) {
        *errpos = p.errpos;
        return p.err;
    }
    *result = v;
    return EXPR_OK;
}

const char *expr_errname(int code)
{
    if (code < 0 || code > EXPR_TOOLONG)
        return "unknown";
    return errnames[code];
}
