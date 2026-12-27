/* link case: needs one member of lib.a and nothing from the other */
#include <stdio.h>
int pulled_fn(int x);
int main(void) { printf("pulled %d\n", pulled_fn(2)); return 0; }
