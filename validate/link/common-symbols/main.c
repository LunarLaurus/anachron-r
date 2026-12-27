/* link case: reads the merged common symbol through an extern declaration */
#include <stdio.h>
extern int counter;
int bump_a(void);
int bump_b(void);

int main(void)
{
    printf("a %d\n", bump_a());
    printf("b %d\n", bump_b());
    printf("counter %d\n", counter);
    return 0;
}
