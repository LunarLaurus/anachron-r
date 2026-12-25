/* corpus: LU solver with partial pivoting, determinant, inverse and residual checks in double
   exercises: double division and multiplication chains, fabs, two dimensional
   arrays passed to functions with a fixed inner size, const array parameters,
   row swaps driven by a pivot table, recursion in cofactor expansion, nested
   loops over rows and columns, a singular matrix rejected by the pivot test
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include <math.h>
#include "matrix.h"

static mat_t A4 = {
    { 4.0, 1.0, 2.0, 0.0, 0.0, 0.0 },
    { 1.0, 5.0, 0.0, 1.0, 0.0, 0.0 },
    { 2.0, 0.0, 6.0, 1.0, 0.0, 0.0 },
    { 0.0, 1.0, 1.0, 3.0, 0.0, 0.0 },
    { 0.0, 0.0, 0.0, 0.0, 0.0, 0.0 },
    { 0.0, 0.0, 0.0, 0.0, 0.0, 0.0 }
};

static mat_t M3 = {
    { 2.0, 1.0, 1.0, 0.0, 0.0, 0.0 },
    { 1.0, 3.0, 2.0, 0.0, 0.0, 0.0 },
    { 1.0, 0.0, 0.0, 0.0, 0.0, 0.0 },
    { 0.0, 0.0, 0.0, 0.0, 0.0, 0.0 },
    { 0.0, 0.0, 0.0, 0.0, 0.0, 0.0 },
    { 0.0, 0.0, 0.0, 0.0, 0.0, 0.0 }
};

static mat_t S3 = {
    { 1.0, 2.0, 3.0, 0.0, 0.0, 0.0 },
    { 2.0, 4.0, 6.0, 0.0, 0.0, 0.0 },
    { 1.0, 0.0, 1.0, 0.0, 0.0, 0.0 },
    { 0.0, 0.0, 0.0, 0.0, 0.0, 0.0 },
    { 0.0, 0.0, 0.0, 0.0, 0.0, 0.0 },
    { 0.0, 0.0, 0.0, 0.0, 0.0, 0.0 }
};

static mat_t W, P, Inv, Big, Hil;
static double xt[MAXN], b[MAXN], x[MAXN], y[MAXN], e[MAXN];
static int piv[MAXN];
static int fails = 0;

static void expect(int ok, const char *what)
{
    if (!ok) {
        printf("FAIL: %s\n", what);
        fails++;
    }
}

static void copy_mat(mat_t dst, mat_t src, int n)
{
    int i, j;

    for (i = 0; i < n; i++)
        for (j = 0; j < n; j++)
            dst[i][j] = src[i][j];
}

/* Values this close to zero print as 0.0000, not as -0.0000 */
static void show_vec(const char *label, const double *v, int n)
{
    int i;

    printf("%-14s", label);
    for (i = 0; i < n; i++) {
        double t = fabs(v[i]) < 0.00005 ? 0.0 : v[i];
        printf(" %8.4f", t);
    }
    printf("\n");
}

static void check_known_system(void)
{
    int sign;
    double d1, d2;

    xt[0] = 1.0;
    xt[1] = -2.0;
    xt[2] = 3.0;
    xt[3] = 0.5;
    mat_vec(b, A4, xt, 4);
    copy_mat(W, A4, 4);
    expect(lu_factor(W, 4, piv, &sign) == 0, "factor known system");
    lu_solve(W, 4, piv, b, x);
    show_vec("solution", x, 4);
    expect(vec_maxdiff(x, xt, 4) < 1e-9, "known solution");

    d1 = lu_det(W, 4, sign);
    d2 = cofactor_det(A4, 4);
    printf("determinant %8.4f, cofactor check %8.4f\n", d1, d2);
    expect(fabs(d1 - d2) < 1e-9, "determinant agrees with cofactors");
}

static void check_inverse(void)
{
    int sign, i, j;
    double unit[MAXN];

    copy_mat(W, M3, 3);
    expect(lu_factor(W, 3, piv, &sign) == 0, "factor inverse matrix");
    for (j = 0; j < 3; j++) {
        for (i = 0; i < 3; i++)
            unit[i] = (i == j) ? 1.0 : 0.0;
        lu_solve(W, 3, piv, unit, e);
        for (i = 0; i < 3; i++)
            Inv[i][j] = e[i];
    }
    printf("inverse of the 3 by 3 matrix:\n");
    for (i = 0; i < 3; i++)
        show_vec("  row", Inv[i], 3);

    mat_mul(P, M3, Inv, 3);
    for (i = 0; i < 3; i++)
        for (j = 0; j < 3; j++)
            expect(fabs(P[i][j] - (i == j ? 1.0 : 0.0)) < 1e-9, "M times inverse");
}

static void check_singular(void)
{
    int sign;
    int rc;

    copy_mat(W, S3, 3);
    rc = lu_factor(W, 3, piv, &sign);
    printf("singular matrix rejected: %s\n", rc != 0 ? "yes" : "no");
    expect(rc != 0, "singular detected");
}

/* Random dense system with a dominant diagonal and integer answers */
static unsigned long state = 77UL;

static double next_small(void)
{
    state = (state * 1103UL + 12345UL) & 0xffffUL;
    return (double)((state >> 4) % 11UL) - 5.0;
}

static void check_random(void)
{
    int i, j, sign;
    double worst = 0.0;

    for (i = 0; i < 6; i++) {
        for (j = 0; j < 6; j++)
            Big[i][j] = next_small() + (i == j ? 30.0 : 0.0);
        xt[i] = next_small();
    }
    mat_vec(b, Big, xt, 6);
    copy_mat(W, Big, 6);
    expect(lu_factor(W, 6, piv, &sign) == 0, "factor random system");
    lu_solve(W, 6, piv, b, x);
    mat_vec(y, Big, x, 6);
    for (i = 0; i < 6; i++) {
        double r = fabs(y[i] - b[i]);
        if (r > worst)
            worst = r;
    }
    show_vec("random x", x, 6);
    show_vec("random true", xt, 6);
    expect(vec_maxdiff(x, xt, 6) < 1e-9, "random solution");
    printf("largest residual below 1e-9: %s\n", worst < 1e-9 ? "yes" : "no");
    expect(worst < 1e-9, "residual");
}

/* Hilbert matrices are badly conditioned; the solution should still
   come out as ones to four decimals */
static void check_hilbert(void)
{
    int i, j, sign;
    double ones[MAXN];

    for (i = 0; i < 4; i++) {
        ones[i] = 1.0;
        for (j = 0; j < 4; j++)
            Hil[i][j] = 1.0 / (double)(i + j + 1);
    }
    mat_vec(b, Hil, ones, 4);
    copy_mat(W, Hil, 4);
    expect(lu_factor(W, 4, piv, &sign) == 0, "factor hilbert");
    lu_solve(W, 4, piv, b, x);
    show_vec("hilbert x", x, 4);
    expect(vec_maxdiff(x, ones, 4) < 1e-6, "hilbert solution");
}

int main(void)
{
    check_known_system();
    check_inverse();
    check_singular();
    check_random();
    check_hilbert();
    printf("%d failures\n", fails);
    return fails ? 1 : 0;
}
