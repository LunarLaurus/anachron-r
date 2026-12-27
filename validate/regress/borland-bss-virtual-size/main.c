/* regression: a large uninitialised array only, so the section holds no initialised data */
#include <stdio.h>
static char pad[20000];
int main(void)
{
    pad[19999] = 7;
    printf("pad %d\n", pad[19999]);
    return 0;
}
