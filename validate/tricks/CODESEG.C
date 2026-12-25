/* Trick: code placed in a named segment with #pragma code_seg, the overlay and resident split of the period.
 * Why: 1990-1993 large programs kept init-only code in a separate segment so it could be discarded after
 *      start-up. #pragma code_seg and #pragma alloc_text chose the segment for each function.
 */
#include <stdio.h>

int initonly(int n);
void __near initnear(void);

#pragma alloc_text(INITTEXT, initnear)

void __near initnear(void)
{
}

#pragma code_seg("OVLTEXT")
int __far overlaycall(int n)
{
    return n * 3;
}
#pragma code_seg()

int initonly(int n)
{
    initnear();
    return n + 1;
}

int main(void)
{
    int r;

    r = initonly(4);
    r += overlaycall(r);
    printf("segments %d\n", r);
    return r & 0x7F;
}
