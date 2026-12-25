/* corpus: A* and Dijkstra path finding on a weighted grid with walls, path validation
   exercises: binary heap in static arrays with index arithmetic, lazy deletion,
              early break out of a loop, long costs, for loops with two counters,
              struct pointers to const data, comma operators in for headers
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "path.h"

static struct grid g;
static int route[PN];
static int route2[PN];
static int fails = 0;
static unsigned long rng_state = 31337UL;

static long next_rand(long span)
{
    rng_state = (rng_state * 1103515245UL + 12345UL) & 0xffffffffUL;
    return (long)((rng_state >> 16) % (unsigned long)span);
}

static void expect(const char *what, long got, long want)
{
    if (got != want) {
        fails++;
    }
    printf("%-26s got %ld want %ld %s\n", what, got, want,
           (got == want) ? "ok" : "BAD");
}

static void open_grid(int cost)
{
    int i;

    for (i = 0; i < PN; i++) {
        g.cost[i] = (unsigned char)cost;
    }
}

/* Checks that the route is a connected chain of open cells from s to t,
   and that its cost, summed over every cell after the first, equals total. */
static int route_ok(const struct grid *gr, const int *p, int n, int s, int t, long total)
{
    int i, a, b, dx, dy;
    long sum = 0L;

    if (p[0] != s || p[n - 1] != t) {
        return 0;
    }
    for (i = 1; i < n; i++) {
        a = p[i - 1];
        b = p[i];
        dx = (a % PW) - (b % PW);
        dy = (a / PW) - (b / PW);
        if (dx < 0) dx = -dx;
        if (dy < 0) dy = -dy;
        if (dx + dy != 1 || gr->cost[b] == 0) {
            return 0;
        }
        sum += gr->cost[b];
    }
    return sum == total;
}

static void known_tests(void)
{
    int n, ok;
    long total;

    open_grid(1);
    ok = find_path(&g, 0, PN - 1, 1, route, &n, &total);
    expect("open grid found", (long)ok, 1L);
    expect("open grid cost", total, 38L);
    expect("open grid nodes", (long)n, 39L);

    open_grid(1);
    for (n = 0; n < 15; n++) {
        g.cost[n * PW + 12] = 0;
    }
    ok = find_path(&g, 0, 23, 1, route, &n, &total);
    expect("wall with gap found", (long)ok, 1L);
    expect("wall detour cost", total, 53L);
    expect("wall detour nodes", (long)n, 54L);
    expect("wall route valid", (long)route_ok(&g, route, n, 0, 23, total), 1L);

    open_grid(1);
    g.cost[(PH - 1) * PW + PW - 2] = 0;
    g.cost[(PH - 2) * PW + PW - 1] = 0;
    ok = find_path(&g, 0, PN - 1, 1, route, &n, &total);
    expect("sealed goal unreachable", (long)ok, 0L);
}

static void random_tests(void)
{
    int trial, s, t, ok1, ok2, n1, n2, cell, bad = 0, reached = 0;
    long c1, c2;

    for (trial = 0; trial < 80; trial++) {
        for (cell = 0; cell < PN; cell++) {
            if (next_rand(5L) == 0L) {
                g.cost[cell] = 0;
            } else {
                g.cost[cell] = (unsigned char)(1 + next_rand(9L));
            }
        }
        s = (int)next_rand((long)PN);
        t = (int)next_rand((long)PN);
        g.cost[s] = 1;
        g.cost[t] = 1;
        ok1 = find_path(&g, s, t, 1, route, &n1, &c1);
        ok2 = find_path(&g, s, t, 0, route2, &n2, &c2);
        if (ok1 != ok2 || (ok1 && c1 != c2)) {
            bad++;
        }
        if (ok1) {
            reached++;
            if (!route_ok(&g, route, n1, s, t, c1) || !route_ok(&g, route2, n2, s, t, c2)) {
                bad++;
            }
        }
    }
    printf("random maps: %d reached, %d disagreements\n", reached, bad);
    expect("A* agrees with Dijkstra", (long)bad, 0L);
}

int main(void)
{
    known_tests();
    random_tests();
    if (fails == 0) {
        printf("path: all checks passed\n");
        return 0;
    }
    printf("path: %d check(s) FAILED\n", fails);
    return 1;
}
