/* regression: a floating constant that does not fit the integer type it is converted to, in a cast and as a static
   initialiser. Out of range in C89 (undefined), so this has no expected output from gcc. */
#include <stdio.h>
static long g = 1e10;
int main(void)
{
    char c = (char)1e10;
    printf("%ld %d\n", g, (int)c);
    return 0;
}
