/* 16.16 fixed point helpers. Only 32-bit unsigned arithmetic is used,
   so the same code is correct with a 16-bit int. */
#ifndef FIXED_H
#define FIXED_H

#define FX_ONE 65536L

long fx_mul(long a, long b);
long fx_div(long a, long b);
long fx_sin(int deg);
long fx_cos(int deg);
void fx_rotate(long *x, long *y, int deg);

#endif
