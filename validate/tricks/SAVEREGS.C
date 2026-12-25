/* Trick: __saveregs functions in hand-written interrupt glue.
 * Why: DOS TSR and mouse-driver code of the period used __saveregs so the compiler preserved every register
 *      on entry and exit, letting a C routine be called from assembly without clobbering the caller's state.
 *      Under /Gw (_WINDOWS is defined) the compiler refuses __saveregs, so the Windows build drops it.
 */
#include <stdio.h>

#ifdef _WINDOWS
#define HOOKATTR __cdecl __near
#else
#define HOOKATTR __cdecl __near __saveregs
#endif

static unsigned int lastcode;

void HOOKATTR savehook(unsigned int code)
{
    lastcode = code;
}

int main(void)
{
    unsigned int i;
    unsigned int acc;

    acc = 0;
    for (i = 1; i <= 5; i++) {
        savehook(i);
        acc += lastcode;
    }
    printf("acc %u last %u\n", acc, lastcode);
    return (int)(acc & 0x7F);
}
