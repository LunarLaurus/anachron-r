#include "colony.h"

static const int dxs[4] = { 1, 0, -1, 0 };
static const int dys[4] = { 0, 1, 0, -1 };

static int rnd(struct world *w, int span)
{
    w->rng = (w->rng * 1103515245UL + 12345UL) & 0xffffffffUL;
    return (int)((w->rng >> 16) % (unsigned long)span);
}

/* New cell = (4 * self + sum of 4 neighbours) / 8. A missing neighbour at
   the edge counts as the cell itself, so the field stays flat there. */
void diffuse(unsigned char *dst, const unsigned char *src)
{
    int x, y, k, c, nx, ny, sum;

    for (y = 0; y < GH; y++) {
        for (x = 0; x < GW; x++) {
            c = y * GW + x;
            sum = 0;
            for (k = 0; k < 4; k++) {
                nx = x + dxs[k];
                ny = y + dys[k];
                if (nx < 0 || ny < 0 || nx >= GW || ny >= GH) sum += src[c]; else {
                    sum += src[ny * GW + nx];
                }
            }
            dst[c] = (unsigned char)((src[c] * 4 + sum) / 8);
        }
    }
}

static int in_grid(int x, int y)
{
    return x >= 0 && y >= 0 && x < GW && y < GH;
}

void world_init(struct world *w, unsigned long seed)
{
    static const int piles[3][3] = { { 4, 4, 2 }, { 28, 20, 2 }, { 6, 18, 3 } };
    int i, x, y, p, dx, dy;

    w->rng = seed;
    w->picked = 0L;
    w->delivered = 0L;
    for (i = 0; i < GW * GH; i++) {
        w->scent[i] = 0;
        w->spare[i] = 0;
        w->food[i] = 0;
    }
    for (p = 0; p < 3; p++) {
        for (y = 0; y < GH; y++) {
            for (x = 0; x < GW; x++) {
                dx = x - piles[p][0];
                dy = y - piles[p][1];
                if (dx * dx + dy * dy <= piles[p][2] * piles[p][2]) w->food[y * GW + x] = 5;
            }
        }
    }
    for (i = 0; i < NANTS; i++) {
        w->ants[i].x = NEST_X;
        w->ants[i].y = NEST_Y;
        w->ants[i].state = SEARCH;
    }
}

/* Carrying ants walk back on the greedy line to the nest. Searching ants
   pick a neighbour in proportion to its scent, plus one for the unexplored. */
static void ant_move(struct world *w, struct ant *a)
{
    int wt[4], total, r, k, nx, ny;

    if (a->state == CARRY) {
        if (a->x != NEST_X && (a->y == NEST_Y || rnd(w, 2) == 0)) a->x += (a->x < NEST_X) ? 1 : -1; else if (a->y != NEST_Y) {
            a->y += (a->y < NEST_Y) ? 1 : -1;
        }
        return;
    }
    total = 0;
    for (k = 0; k < 4; k++) {
        nx = a->x + dxs[k];
        ny = a->y + dys[k];
        wt[k] = in_grid(nx, ny) ? (int)w->scent[ny * GW + nx] + 1 : 0;
        total += wt[k];
    }
    r = rnd(w, total);
    for (k = 0; k < 4; k++) {
        if (r < wt[k]) break;
        r -= wt[k];
    }
    a->x += dxs[k];
    a->y += dys[k];
}

static void ant_step(struct world *w, struct ant *a)
{
    int cell = a->y * GW + a->x;

    switch (a->state) {
    case SEARCH:
        if (w->food[cell] > 0) {
            w->food[cell]--;
            w->picked++;
            a->state = CARRY;
        }
        break;
    case CARRY:
        if (a->x == NEST_X && a->y == NEST_Y) {
            w->delivered++;
            a->state = SEARCH;
        } else if (w->scent[cell] < 250) {
            w->scent[cell] = (unsigned char)(w->scent[cell] + 6);
        }
        break;
    default:
        a->state = SEARCH;
        break;
    }
    ant_move(w, a);
}

void world_step(struct world *w)
{
    int i;

    diffuse(w->spare, w->scent);
    for (i = 0; i < GW * GH; i++) w->scent[i] = (unsigned char)(w->spare[i] - w->spare[i] / 32);
    for (i = 0; i < NANTS; i++) ant_step(w, &w->ants[i]);
}

long food_total(const unsigned char *food)
{
    long n = 0L;
    int i;

    for (i = 0; i < GW * GH; i++) n += food[i];
    return n;
}

long carried_total(const struct world *w)
{
    long n = 0L;
    int i;

    for (i = 0; i < NANTS; i++) {
        if (w->ants[i].state == CARRY) n++;
    }
    return n;
}

unsigned long grid_hash(const unsigned char *g, int n)
{
    unsigned long h = 5381UL;
    int i;

    for (i = 0; i < n; i++) h = ((h << 5) + h + (unsigned long)g[i]) & 0xffffffffUL;
    return h;
}
