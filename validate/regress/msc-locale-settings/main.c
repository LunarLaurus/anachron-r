/* regression: reads the numeric settings of the current locale, as the run-time does on start-up */
#include <stdio.h>
#include <locale.h>
int main(void)
{
    struct lconv *lc;
    setlocale(LC_ALL, "C");
    lc = localeconv();
    printf("decimal [%s]\n", lc->decimal_point);
    printf("thousands [%s]\n", lc->thousands_sep);
    printf("int digits %d\n", (int)lc->int_frac_digits);
    return 0;
}
