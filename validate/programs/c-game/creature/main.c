/* corpus: creature behaviour state machine with a function-pointer handler table and bit-field status flags
   exercises: indirect calls through a const table indexed by enum, bit-field reads and writes,
              struct pointers passed between creatures, early returns in handlers,
              nested loops over a small population, unsigned long generator
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "creature.h"

#define NC 12
#define TICKS 400

static struct creature pop[NC];
static struct view views[NC];
static int fails = 0;

static int abs_int(int v)
{
    return (v < 0) ? -v : v;
}

static void expect(const char *what, long got, long want)
{
    if (got != want) fails++;
    printf("%-26s got %ld want %ld %s\n", what, got, want,
           (got == want) ? "ok" : "BAD");
}

static void set_creature(struct creature *c, int x, int y, int hp, int energy, int state)
{
    c->x = x; c->y = y; c->hp = hp; c->energy = energy; c->state = state;
    c->f.alive = 1; c->f.hungry = 0; c->f.angry = 0; c->f.fled = 0; c->f.kind = 0;
}

static void scripted_tests(void)
{
    struct creature a, b, foe;
    struct view v;

    set_creature(&a, 5, 5, 0, 8, ST_IDLE);
    v.enemy_dist = 9;
    v.food_near = 0;
    v.foe = 0;
    creature_tick(&a, &v);
    expect("dead state", (long)a.state, (long)ST_DEAD);
    expect("dead alive bit", (long)a.f.alive, 0L);

    set_creature(&a, 5, 5, 10, 8, ST_IDLE);
    set_creature(&foe, 6, 5, 10, 8, ST_IDLE);
    foe.f.kind = 1;
    a.f.angry = 1;
    v.enemy_dist = 1;
    v.foe = &foe;
    expect("angry idle attacks", (long)creature_tick(&a, &v), (long)ST_ATTACK);
    creature_tick(&a, &v);
    expect("attack hurts foe", (long)foe.hp, 8L);

    a.f.angry = 0;
    a.state = ST_IDLE;
    expect("calm idle flees", (long)creature_tick(&a, &v), (long)ST_FLEE);

    set_creature(&b, 2, 2, 10, 9, ST_SLEEP);
    v.enemy_dist = 9;
    v.foe = 0;
    expect("sleep wakes at 10", (long)creature_tick(&b, &v), (long)ST_IDLE);
    expect("sleep energy", (long)b.energy, 10L);

    set_creature(&b, 2, 2, 10, 2, ST_IDLE);
    creature_tick(&b, &v);
    expect("low energy sets hungry", (long)b.f.hungry, 1L);

    set_creature(&foe, 3, 3, 10, 8, ST_IDLE);
    foe.f.kind = 0;
    set_creature(&a, 4, 4, 10, 8, ST_ATTACK);
    a.f.kind = 0;
    v.foe = &foe;
    v.enemy_dist = 1;
    expect("no friendly fire", (long)creature_tick(&a, &v), (long)ST_IDLE);
    expect("friendly foe intact", (long)foe.hp, 10L);
}

static void population_run(void)
{
    int t, i, j, best, d, bad = 0, hist[ST_COUNT];
    long hp_sum = 0L;

    creature_seed(9001UL);
    for (i = 0; i < NC; i++) {
        set_creature(&pop[i], (i * 7) % CW, (i * 5) % CH, 10, 8, ST_IDLE);
        pop[i].f.kind = (unsigned int)(i % 3);
        pop[i].f.angry = (unsigned int)((i & 1) ? 1 : 0);
    }
    for (t = 0; t < TICKS; t++) {
        for (i = 0; i < NC; i++) {
            best = 999;
            views[i].foe = 0;
            for (j = 0; j < NC; j++) {
                if (j == i || !pop[j].f.alive || pop[j].f.kind == pop[i].f.kind) continue;
                d = abs_int(pop[i].x - pop[j].x) + abs_int(pop[i].y - pop[j].y);
                if (d < best) {
                    best = d;
                    views[i].foe = &pop[j];
                }
            }
            views[i].enemy_dist = best;
            views[i].food_near = ((pop[i].x + pop[i].y + t) % 5 == 0);
        }
        for (i = 0; i < NC; i++) {
            creature_tick(&pop[i], &views[i]);
            if (pop[i].energy < 0 || pop[i].f.kind > 2 || pop[i].state < 0 || pop[i].state >= ST_COUNT) bad++;
            if (!pop[i].f.alive && pop[i].state != ST_DEAD) bad++;
        }
    }
    for (i = 0; i < ST_COUNT; i++) hist[i] = 0;
    for (i = 0; i < NC; i++) {
        hist[pop[i].state]++;
        hp_sum += pop[i].hp;
    }
    printf("final states:");
    for (i = 0; i < ST_COUNT; i++) printf(" %d", hist[i]);
    printf("\nfinal hp sum %ld\n", hp_sum);
    expect("state invariant breaks", (long)bad, 0L);
}

int main(void)
{
    scripted_tests();
    population_run();
    if (fails == 0) {
        printf("creature: all checks passed\n");
        return 0;
    }
    printf("creature: %d check(s) FAILED\n", fails);
    return 1;
}
