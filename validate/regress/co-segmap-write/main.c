/* regression: several code and data segments, built without debugging records, then linked with /CO */
#include <stdio.h>
int helper_value(int n);
static long table[64];
int main(void)
{
    int i;
    for (i = 0; i < 64; i++) table[i] = helper_value(i);
    printf("%ld\n", table[63]);
    return 0;
}
