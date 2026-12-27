/* link case: enough code and data to make a map with several segments */
#include <stdio.h>
int helper_sum(int n);
static char buffer[700];
static long wide[200];
int main(void)
{
    int i;
    for (i = 0; i < 200; i++) wide[i] = (long)i;
    printf("sum %d\n", helper_sum(20));
    printf("wide %ld buffer %d\n", wide[199], (int)sizeof(buffer));
    return 0;
}
