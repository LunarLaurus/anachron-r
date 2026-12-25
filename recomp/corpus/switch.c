#include <stdio.h>
int classify(int n) { switch (n) { case 0: return 10; case 1: return 20; case 2: return 33; case 7: return 44; default: return -1; } }
int main(void) { printf("%d\n", classify(7)); return 0; }
