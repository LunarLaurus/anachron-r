/* corpus: recursive descent evaluator for integer expressions, with error columns
   exercises: deep recursion through precedence levels, switch on characters and
              token kinds, checked arithmetic on long, parser state passed by
              pointer, const table of structs, right associative operators
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "parse.h"

struct testcase {
    const char *text;
    long want;      /* expected value when wanterr is EXPR_OK */
    int wanterr;
};

static const struct testcase cases[] = {
    { "2+3*4", 14L, EXPR_OK },
    { "(2+3)*4", 20L, EXPR_OK },
    { "2^3^2", 512L, EXPR_OK },
    { "-2^2", -4L, EXPR_OK },
    { "100/7%4", 2L, EXPR_OK },
    { "-(3+4)*2", -14L, EXPR_OK },
    { " 10 - 4 - 3 ", 3L, EXPR_OK },
    { "1000*1000", 1000000L, EXPR_OK },
    { "2^29", 536870912L, EXPR_OK },
    { "1/0", 0L, EXPR_DIVZERO },
    { "2+", 0L, EXPR_SYNTAX },
    { "(1+2", 0L, EXPR_SYNTAX },
    { "1000000*1001", 0L, EXPR_OVERFLOW },
    { "999999999+999999999", 0L, EXPR_OVERFLOW },
    { "2^30", 0L, EXPR_OVERFLOW },
    { "7/-2", 0L, EXPR_DOMAIN },
    { "2^-1", 0L, EXPR_SYNTAX },
    { "3 $ 4", 0L, EXPR_SYNTAX }
};

int main(void)
{
    int i;
    int n = (int)(sizeof cases / sizeof cases[0]);
    int fails = 0;

    printf("expression evaluator, %d cases\n", n);
    for (i = 0; i < n; i++) {
        long got = 0;
        int errpos = 0;
        int code = expr_eval(cases[i].text, &got, &errpos);
        int good = code == cases[i].wanterr
                   && (code != EXPR_OK || got == cases[i].want);

        if (code == EXPR_OK)
            printf("%-22s = %ld", cases[i].text, (long)got);
        else
            printf("%-22s : %s at column %d", cases[i].text,
                   expr_errname(code), (int)(errpos + 1));
        if (good) {
            printf("\n");
        } else {
            printf("  FAIL\n");
            fails++;
        }
    }
    printf("%d of %d checks passed\n", (int)(n - fails), n);
    return fails ? 1 : 0;
}
