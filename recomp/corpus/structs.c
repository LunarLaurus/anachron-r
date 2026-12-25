#include <stdio.h>
struct pt { int x, y; char tag[8]; };
static struct pt pts[4];
int main(void) { int i; for (i = 0; i < 4; i++) { pts[i].x = i; pts[i].y = i * i; } printf("%d\n", pts[3].y); return 0; }
