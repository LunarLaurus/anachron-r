/* corpus: switch statements of every shape the code generator treats differently
   exercises: dense jump table 0 to 9 with fall-through, sparse cases far apart, negative case labels, a default in the
   middle of the labels, a switch inside a loop with break and continue, nested switches, a switch on a long
   needs: c89
   bits: 16 32 */
#include <stdio.h>

static long dense(int v)
{
    long r = 0;

    switch (v) {
    case 0: r += 1;
    case 1: r += 2;
    case 2: r += 4; break;
    case 3: r += 8; break;
    case 4: r += 16;
    case 5: r += 32; break;
    case 6: r = r * 3; break;
    case 7: r = -r; break;
    case 8: break;
    case 9: r = 99; break;
    }
    return r;
}

static long sparse(int v)
{
    switch (v) {
    case -5: return 1001L;
    case 100: return 2002L;
    case 1000: return 3003L;
    case 5000: return 4004L;
    default: return -1L;
    case 0: return 5005L;
    }
}

static long nested(int a, int b)
{
    long r = 0;

    switch (a) {
    case 1:
        switch (b) {
        case 1: r = 11; break;
        case 2: r = 12; break;
        default: r = 19; break;
        }
        break;
    case 2:
        switch (b) {
        case 9: return 29L;
        }
        r = 22;
        break;
    default:
        r = 0;
    }
    return r;
}

static long on_long(long v)
{
    switch (v) {
    case 0L: return 7L;
    case 70000L: return 8L;
    case -70000L: return 9L;
    }
    return 10L;
}

int main(void)
{
    long total = 0;
    int i;

    for (i = 0; i <= 10; i++) {
        long d = dense(i);
        printf("dense %d = %ld\n", i, d);
        total += d;
    }
    printf("dense total %ld\n", total);

    for (i = -6; i <= 5001; i++) {
        if (i == 2 || i == 3) continue;
        if (i == 4) { printf("sparse stop at %d\n", i); }
        if (i == -5 || i == 0 || i == 100 || i == 1000 || i == 5000 || i == 77) {
            printf("sparse %d = %ld\n", i, sparse(i));
        }
    }

    printf("nested %ld %ld %ld %ld %ld\n", nested(1, 1), nested(1, 2), nested(1, 5), nested(2, 9), nested(2, 3));
    printf("nested default %ld\n", nested(7, 7));
    printf("long %ld %ld %ld %ld\n", on_long(0L), on_long(70000L), on_long(-70000L), on_long(5L));

    for (i = 0; i < 12; i++) {
        switch (i % 4) {
        case 0: continue;
        case 1: if (i > 6) break; total += 1; break;
        default: total += 100;
        }
        total += 1000;
    }
    printf("loop total %ld\n", total);
    return 0;
}
