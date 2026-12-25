#ifndef MATRIX_H
#define MATRIX_H

#define MAXN 6

typedef double mat_t[MAXN][MAXN];

/* LU factorisation with partial pivoting, done in place. piv[k] records
   the row swapped with row k, and *sign is +1 or -1 for the number of
   swaps. Returns 0, or -1 when a pivot is too small to divide by. */
int lu_factor(mat_t a, int n, int *piv, int *sign);

/* Solves A x = b from the factors left by lu_factor */
void lu_solve(mat_t lu, int n, const int *piv, const double *b, double *x);

/* Determinant from the factors and the swap sign */
double lu_det(mat_t lu, int n, int sign);

/* Determinant by cofactor expansion, slow, used as an independent check */
double cofactor_det(mat_t a, int n);

/* r = a * b for n by n matrices. r must not alias a or b. */
void mat_mul(mat_t r, mat_t a, mat_t b, int n);

/* y = a * x */
void mat_vec(double *y, mat_t a, const double *x, int n);

/* Largest absolute difference between two vectors */
double vec_maxdiff(const double *a, const double *b, int n);

#endif
