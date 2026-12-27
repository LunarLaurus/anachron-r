/* regression: the header turned into a precompiled header */
#include <stdio.h>
#define SCALE 3
static int scale_it(int v) { return v * SCALE; }
