#include <math.h>
#include "matrix.h"

void mat_mul(mat_t r, mat_t a, mat_t b, int n)
{
    int i, j, k;
    double s;

    /* the k loop is innermost, so b is read down a column while the row of a stays put */
    for (i = 0; i < n; i++) {
        for (j = 0; j < n; j++) {
            s = 0.0;
            for (k = 0; k < n; k++)
                s += a[i][k] * b[k][j];
            r[i][j] = s;
        }
    }
}

void mat_vec(double *y, mat_t a, const double *x, int n)
{
    int i, j;
    double s;

    for (i = 0; i < n; i++) {
        s = 0.0;
        for (j = 0; j < n; j++)
            s += a[i][j] * x[j];
        y[i] = s;
    }
}

double vec_maxdiff(const double *a, const double *b, int n)
{
    double worst = 0.0, d;
    int i;

    for (i = 0; i < n; i++) {
        d = fabs(a[i] - b[i]);
        if (d > worst)
            worst = d;
    }
    return worst;
}
