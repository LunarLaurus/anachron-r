/* Trick: __loadds functions that reload DS on entry.
 * Why: callbacks and interrupt-style routines in 1990-1993 Windows and DOS code had to reload the data
 *      segment themselves, because the caller's DS was not the module's DS. __loadds emits that prologue.
 */
#include <stdio.h>

int callcount;
static char tag[8] = "ticks";

int __loadds __far countcall(int step)
{
    callcount += step;
    return callcount + (int)tag[0];
}

int __loadds nearcount(int step)
{
    callcount -= step;
    return callcount;
}

int main(void)
{
    int (__far *fn)(int);
    int r;

    fn = countcall;
    r = fn(3);
    r += nearcount(1);
    printf("result %d count %d\n", r, callcount);
    return r & 0x7F;
}
