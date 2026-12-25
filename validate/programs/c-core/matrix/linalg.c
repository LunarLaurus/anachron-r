#include <math.h>
#include "matrix.h"

#define PIVOT_EPS 1e-12

int lu_factor(mat_t a, int n, int *piv, int *sign)
{
    int i, j, k, p;
    double t;

    *sign = 1;
    for (k = 0; k < n; k++) {
        /* largest magnitude in the column keeps the multipliers at most 1 */
        p = k;
        for (i = k + 1; i < n; i++) {
            if (fabs(a[i][k]) > fabs(a[p][k]))
                p = i;
        }
        piv[k] = p;
        if (fabs(a[p][k]) < PIVOT_EPS)
            return -1;
        if (p != k) {
            for (j = 0; j < n; j++) {
                t = a[k][j];
                a[k][j] = a[p][j];
                a[p][j] = t;
            }
            *sign = -*sign;
        }
        for (i = k + 1; i < n; i++) {
            a[i][k] /= a[k][k];
            for (j = k + 1; j < n; j++)
                a[i][j] -= a[i][k] * a[k][j];
        }
    }
    return 0;
}

void lu_solve(mat_t lu, int n, const int *piv, const double *b, double *x)
{
    int i, j, k;
    double t;

    for (i = 0; i < n; i++)
        x[i] = b[i];
    /* replay the row swaps in the order they were made */
    for (k = 0; k < n; k++) {
        t = x[k];
        x[k] = x[piv[k]];
        x[piv[k]] = t;
    }
    /* L has a unit diagonal, so forward substitution divides by nothing */
    for (i = 1; i < n; i++) {
        for (j = 0; j < i; j++)
            x[i] -= lu[i][j] * x[j];
    }
    for (i = n - 1; i >= 0; i--) {
        for (j = i + 1; j < n; j++)
            x[i] -= lu[i][j] * x[j];
        x[i] /= lu[i][i];
    }
}

double lu_det(mat_t lu, int n, int sign)
{
    double d = (double)sign;
    int i;

    for (i = 0; i < n; i++)
        d *= lu[i][i];
    return d;
}

/* Minor of a with row 0 and column col removed, sized m by m */
static void minor_of(mat_t out, mat_t a, int m, int col)
{
    int i, j, c;

    for (i = 1; i < m; i++) {
        c = 0;
        for (j = 0; j < m; j++) {
            if (j == col)
                continue;
            out[i - 1][c++] = a[i][j];
        }
    }
}

double cofactor_det(mat_t a, int n)
{
    mat_t sub;
    double d = 0.0;
    int j;

    if (n == 1)
        return a[0][0];
    for (j = 0; j < n; j++) {
        minor_of(sub, a, n, j);
        d += (j % 2 == 0 ? 1.0 : -1.0) * a[0][j] * cofactor_det(sub, n - 1);
    }
    return d;
}
