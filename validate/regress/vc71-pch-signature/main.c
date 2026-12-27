/* regression: uses the precompiled header made by pch.c */
#include "pch.h"
int pch_value(void);
int main(void) { printf("%d\n", pch_value()); return 0; }
