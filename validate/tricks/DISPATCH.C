/* Trick: a table of function pointers for command dispatch.
 * Why: 1990-1993 game engines routed commands, menu entries and sprite behaviours through static tables
 *      of function pointers rather than long if chains. The table is indexed and called in one expression.
 */
#include <stdio.h>

typedef int (*handler_t)(int);

static int hmove(int v) { return v + 1; }
static int hfire(int v) { return v * 2; }
static int hdie(int v) { return -v; }

static handler_t handlers[] = { hmove, hfire, hdie };

int main(void)
{
    int i;
    int value;
    handler_t fn;

    value = 5;
    for (i = 0; i < 3; i++) {
        fn = handlers[i];
        value = fn(value);
    }
    printf("dispatch %d\n", value);
    printf("count %u\n", (unsigned)(sizeof(handlers) / sizeof(handlers[0])));
    return value & 0x7F;
}
