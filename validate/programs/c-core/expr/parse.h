#ifndef PARSE_H
#define PARSE_H

/* Error codes returned by expr_eval. EXPR_OK must stay zero. */
enum expr_err {
    EXPR_OK = 0,
    EXPR_SYNTAX,
    EXPR_DIVZERO,
    EXPR_OVERFLOW,
    EXPR_DOMAIN,
    EXPR_TOOLONG
};

#define EXPR_MAXLEN 200

int expr_eval(const char *text, long *result, int *errpos);
const char *expr_errname(int code);

#endif
