/* Trick: setjmp and longjmp as a non-local exit from deep recursion.
 * Why: 1990-1993 parsers, game state machines and error recovery used setjmp/longjmp to unwind several
 *      call levels at once, since the language had no exceptions. The jmp_buf must survive the call.
 */
#include <setjmp.h>
#include <stdio.h>

static jmp_buf recover;
static int depth;

static void descend(int level)
{
    depth = level;
    if (level == 5) {
        longjmp(recover, level * 10);
    }
    descend(level + 1);
}

int main(void)
{
    int code;

    code = setjmp(recover);
    if (code == 0) {
        descend(1);
        printf("not reached\n");
        return 1;
    }
    printf("recovered %d depth %d\n", code, depth);
    return code & 0x7F;
}
