#include "path.h"

#define HEAP 2048
#define INF 30000L

/* Lazy binary min-heap: a node may sit in it more than once, and the
   stale copies are skipped when popped. */
static long hkey[HEAP];
static int hnode[HEAP];
static int hcount;
static long dist[PN];
static int parent[PN];
static unsigned char closed[PN];

static void heap_push(long key, int node)
{
    int i, p;
    long tk;
    int tn;

    i = hcount++;
    hkey[i] = key;
    hnode[i] = node;
    while (i > 0) {
        p = (i - 1) / 2;
        if (hkey[p] <= hkey[i])
            break;
        tk = hkey[p]; hkey[p] = hkey[i]; hkey[i] = tk;
        tn = hnode[p]; hnode[p] = hnode[i]; hnode[i] = tn;
        i = p;
    }
}

static void heap_pop(long *key, int *node)
{
    int i, c;
    long tk;
    int tn;

    *key = hkey[0];
    *node = hnode[0];
    hcount--;
    hkey[0] = hkey[hcount];
    hnode[0] = hnode[hcount];
    i = 0;
    for (;;) {
        c = 2 * i + 1;
        if (c >= hcount)
            break;
        if (c + 1 < hcount && hkey[c + 1] < hkey[c])
            c++;
        if (hkey[i] <= hkey[c])
            break;
        tk = hkey[c]; hkey[c] = hkey[i]; hkey[i] = tk;
        tn = hnode[c]; hnode[c] = hnode[i]; hnode[i] = tn;
        i = c;
    }
}

static long heuristic(int a, int goal)
{
    long dx, dy;

    dx = (a % PW) - (goal % PW);
    dy = (a / PW) - (goal / PW);
    if (dx < 0)
        dx = -dx;
    if (dy < 0)
        dy = -dy;
    return dx + dy;
}

int find_path(const struct grid *g, int start, int goal, int use_h,
              int *path, int *plen, long *total)
{
    static const int ox[4] = { 1, 0, -1, 0 };
    static const int oy[4] = { 0, 1, 0, -1 };
    int i, u, v, k, n, x, y, nx, ny;
    long key, nd;

    for (i = 0; i < PN; i++) {
        dist[i] = INF;
        parent[i] = -1;
        closed[i] = 0;
    }
    hcount = 0;
    dist[start] = 0L;
    heap_push(use_h ? heuristic(start, goal) : 0L, start);
    while (hcount > 0) {
        heap_pop(&key, &u);
        if (closed[u])
            continue;
        closed[u] = 1;
        if (u == goal)
            break;
        x = u % PW;
        y = u / PW;
        for (k = 0; k < 4; k++) {
            nx = x + ox[k];
            ny = y + oy[k];
            if (nx < 0 || ny < 0 || nx >= PW || ny >= PH)
                continue;
            v = ny * PW + nx;
            if (g->cost[v] == 0 || closed[v])
                continue;
            nd = dist[u] + g->cost[v];
            if (nd < dist[v]) {
                dist[v] = nd;
                parent[v] = u;
                heap_push(nd + (use_h ? heuristic(v, goal) : 0L), v);
            }
        }
    }
    if (dist[goal] >= INF)
        return 0;
    n = 0;
    for (v = goal; v != -1; v = parent[v])
        n++;
    *plen = n;
    *total = dist[goal];
    for (v = goal, i = n - 1; v != -1; v = parent[v], i--)
        path[i] = v;
    return 1;
}
