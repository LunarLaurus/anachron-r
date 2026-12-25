#include <stdio.h>
#include <math.h>
double f(double x) { return sqrt(x) * 2.5 + x / 3.0; }
int main(void) { printf("%f\n", f(10.0)); return 0; }
