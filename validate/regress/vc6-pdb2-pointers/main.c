/* regression: several functions and globals so the PDB has many streams */
#include <stdio.h>
int helper_mul(int a, int b);
int g_values[40];
int main(void) { int i; for (i = 0; i < 40; i++) g_values[i] = helper_mul(i, 3); printf("%d\n", g_values[39]); return 0; }
