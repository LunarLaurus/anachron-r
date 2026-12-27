/* link case: three objects, one program. Checks that globals resolve across objects and that statics stay private. */
#include <stdio.h>

extern long shared_total;
extern int table_size;
extern long table_values[];
long util_total(int n);
static int hidden = 5;

int main(void)
{
    printf("hidden %d\n", hidden);
    printf("util %ld\n", util_total(4));
    printf("shared %ld\n", shared_total);
    printf("table %d %ld %ld\n", table_size, table_values[0], table_values[table_size - 1]);
    return 0;
}
