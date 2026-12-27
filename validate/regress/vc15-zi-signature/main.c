/* regression: a debug build, so the compiler writes MSVC.PDB and a signature into the object */
#include <stdio.h>
int main(void) { printf("zi\n"); return 0; }
