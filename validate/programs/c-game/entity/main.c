/* corpus: entity pool and intrusive doubly linked list with a unit update loop
   exercises: pointer chasing through linked lists, unlink during traversal, free list
              recycling, function pointer callbacks on death, bit-field team tags,
              structs passed by pointer with many fields, nested pair loops
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "entity.h"

static int fails = 0;
static long deaths = 0L;
static unsigned long rng_state = 606UL;

static long next_rand(long span)
{
    rng_state = (rng_state * 1103515245UL + 12345UL) & 0xffffffffUL;
    return (long)((rng_state >> 16) % (unsigned long)span);
}

static void expect(const char *what, long got, long want)
{
    if (got != want) fails++;
    printf("%-26s got %ld want %ld %s\n", what, got, want,
           (got == want) ? "ok" : "BAD");
}

static void count_death(struct entity *e)
{
    (void)e;
    deaths++;
}

static struct entity *spawn(struct elist *l, int id, int x, int y, int vx, int vy, int hp, int team)
{
    struct entity *e = pool_alloc();
    if (e == 0) { fails++; return 0; }
    e->id = id; e->x = x; e->y = y; e->vx = vx; e->vy = vy;
    e->hp = hp; e->bounces = 0; e->team = (unsigned int)team; e->on_death = count_death;
    elist_push(l, e);
    return e;
}

static long id_sum(const struct elist *l)
{
    const struct entity *e;
    long s = 0L;

    for (e = l->head; e; e = e->next) s += e->id;
    return s;
}

static void list_tests(void)
{
    struct elist l;
    struct entity *mid;
    long kills = 0L;
    int i;
    pool_init();
    elist_init(&l);
    for (i = 0; i < 10; i++) spawn(&l, i, i, 0, 0, 0, 50, i % 2);
    expect("list count", (long)l.count, 10L);
    expect("id sum", id_sum(&l), 45L);

    mid = l.head->next->next;
    elist_unlink(&l, mid);
    pool_free(mid);
    expect("sum after unlink", id_sum(&l), 43L);

    elist_init(&l);
    spawn(&l, 0, 1, 5, -2, 0, 100, 0);
    world_tick(&l, &kills);
    expect("bounce x after 1", (long)l.head->x, 1L);
    expect("bounce vx after 1", (long)l.head->vx, 2L);
    expect("bounce count", (long)l.head->bounces, 1L);
    world_tick(&l, &kills);
    expect("bounce x after 2", (long)l.head->x, 3L);
}

static void death_tests(void)
{
    struct elist l;
    long kills = 0L;

    pool_init();
    elist_init(&l);
    deaths = 0L;
    spawn(&l, 1, 10, 10, 0, 0, 3, 0);
    spawn(&l, 2, 11, 10, 0, 0, 3, 1);
    spawn(&l, 3, 30, 3, 0, 0, 9, 0);
    world_tick(&l, &kills);
    expect("kills this tick", kills, 2L);
    expect("death callbacks", deaths, 2L);
    expect("survivors", (long)l.count, 1L);
}

static void battle(void)
{
    struct elist l;
    struct entity *e;
    long kills = 0L, bad = 0L, tick, bounce_total = 0L;
    int i, n;

    pool_init();
    elist_init(&l);
    deaths = 0L;
    for (i = 0; i < 30; i++) {
        int x, y, vx, vy, hp, team;     /* one draw a statement: C leaves the order of arguments open */

        x = (int)next_rand(EW);
        y = (int)next_rand(EH);
        vx = (int)next_rand(5L) - 2;
        vy = (int)next_rand(5L) - 2;
        hp = 6 + (int)next_rand(4L);
        team = (int)next_rand(2L);
        spawn(&l, i, x, y, vx, vy, hp, team);
    }
    for (tick = 0; tick < 300; tick++) {
        world_tick(&l, &kills);
        n = 0;
        for (e = l.head; e; e = e->next) {
            n++;
            if (e->x < 0 || e->y < 0 || e->x >= EW || e->y >= EH) bad++;
        }
        if (n != l.count || pool_free_count() + l.count != POOL) bad++;
    }
    for (e = l.head; e; e = e->next) bounce_total += e->bounces;
    printf("battle: %d survive, %ld killed, %ld bounces\n", l.count, kills, bounce_total);
    expect("kills match callbacks", kills, deaths);
    expect("units accounted for", kills + l.count, 30L);
    expect("list and pool agree", bad, 0L);
}

int main(void)
{
    list_tests();
    death_tests();
    battle();
    if (fails == 0) {
        printf("entity: all checks passed\n");
        return 0;
    }
    printf("entity: %d check(s) FAILED\n", fails);
    return 1;
}
