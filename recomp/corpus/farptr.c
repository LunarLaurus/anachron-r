#include <stdio.h>
#include <dos.h>
int far *p;
int main(void) { p = (int far *)MK_FP(0xB800, 0); printf("%p\n", (void *)p); return 0; }
