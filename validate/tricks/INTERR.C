/* Trick: __interrupt handlers reached through a far function pointer.
 * Why: DOS programmers hooked vectors with _dos_setvect and chained the old vector with _chain_intr. The
 *      handler is an __interrupt __far function, which saves and restores every register itself.
 */
#include <stdio.h>

static volatile unsigned int hits;

void __interrupt __far tickhook(void)
{
    hits++;
}

int main(void)
{
    void (__interrupt __far *handler)(void);

    handler = tickhook;
    hits = 0;
    printf("handler set %d\n", handler != (void (__interrupt __far *)(void))0);
    printf("hits %u\n", hits);
    return 0;
}
