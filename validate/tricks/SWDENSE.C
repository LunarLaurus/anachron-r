/* Trick: dense switch that the compiler turns into a jump table.
 * Why: game command dispatchers in 1990-1993 used switch on a small contiguous range of opcodes. Dense case
 *      labels let the optimising compiler emit an indexed jump table rather than a chain of compares.
 */
#include <stdio.h>

static int dispatch(int op, int arg)
{
    switch (op) {
    case 0: return arg + 1;
    case 1: return arg * 2;
    case 2: return arg - 3;
    case 3: return arg / 2;
    case 4: return arg % 5;
    case 5: return arg << 1;
    case 6: return arg >> 1;
    case 7: return ~arg;
    case 8: return -arg;
    case 9: return arg ^ 0x55;
    default: return 0;
    }
}

int main(void)
{
    int op;
    int acc;

    acc = 0;
    for (op = -1; op <= 10; op++) {
        acc += dispatch(op, 37);
    }
    printf("dense %d\n", acc);
    return acc & 0x7F;
}
