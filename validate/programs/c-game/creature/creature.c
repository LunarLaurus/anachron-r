#include "creature.h"

typedef int (*handler_fn)(struct creature *c, struct view *v);

static unsigned long cr_state = 1UL;

void creature_seed(unsigned long s)
{
    cr_state = s;
}

static int crand(int span)
{
    cr_state = (cr_state * 1103515245UL + 12345UL) & 0xffffffffUL;
    return (int)((cr_state >> 16) % (unsigned long)span);
}

static void clamp_pos(struct creature *c)
{
    if (c->x < 0) c->x = 0;
    if (c->y < 0) c->y = 0;
    if (c->x >= CW) c->x = CW - 1;
    if (c->y >= CH) c->y = CH - 1;
}

static void wander(struct creature *c)
{
    static const int dx[5] = { 1, -1, 0, 0, 0 };
    static const int dy[5] = { 0, 0, 1, -1, 0 };
    int k = crand(5);

    c->x += dx[k];
    c->y += dy[k];
    clamp_pos(c);
}

/* Step one cell directly away from the nearest enemy, if there is one. */
static void step_away(struct creature *c, const struct view *v)
{
    if (v->foe == 0) {
        wander(c);
        return;
    }
    c->x += (c->x > v->foe->x) ? 1 : -1;
    c->y += (c->y > v->foe->y) ? 1 : -1;
    clamp_pos(c);
}

static int h_idle(struct creature *c, struct view *v)
{
    if (c->f.hungry)
        return ST_EAT;
    if (v->enemy_dist <= 2)
        return c->f.angry ? ST_ATTACK : ST_FLEE;
    return (crand(3) == 0) ? ST_WANDER : ST_IDLE;
}

static int h_wander(struct creature *c, struct view *v)
{
    if (v->enemy_dist <= 2)
        return c->f.angry ? ST_ATTACK : ST_FLEE;
    wander(c);
    c->energy--;
    if (c->f.hungry)
        return ST_EAT;
    return (crand(4) == 0) ? ST_IDLE : ST_WANDER;
}

/* Eating needs food in range. Hunger clears once energy reaches six. */
static int h_eat(struct creature *c, struct view *v)
{
    if (!v->food_near)
        return ST_WANDER;
    c->energy += 2;
    if (c->energy >= 6)
        c->f.hungry = 0;
    return c->f.hungry ? ST_EAT : ST_IDLE;
}

static int h_flee(struct creature *c, struct view *v)
{
    step_away(c, v);
    c->energy -= 2;
    c->f.fled = 1;
    return (v->enemy_dist > 4) ? ST_IDLE : ST_FLEE;
}

/* Creatures of the same kind never fight each other. */
static int h_attack(struct creature *c, struct view *v)
{
    if (v->foe == 0 || v->foe->f.kind == c->f.kind)
        return ST_IDLE;
    v->foe->hp -= 2;
    c->energy -= 2;
    return (v->foe->hp <= 0) ? ST_IDLE : ST_ATTACK;
}

static int h_sleep(struct creature *c, struct view *v)
{
    (void)v;
    c->energy++;
    return (c->energy >= 10) ? ST_IDLE : ST_SLEEP;
}

static int h_dead(struct creature *c, struct view *v)
{
    (void)c;
    (void)v;
    return ST_DEAD;
}

/* Indexed by enum cstate, so the state number is the only lookup needed. */
static const handler_fn table[ST_COUNT] = {
    h_idle, h_wander, h_eat, h_flee, h_attack, h_sleep, h_dead
};

int creature_tick(struct creature *c, struct view *v)
{
    int next;

    if (c->hp <= 0)
        c->f.alive = 0;
    if (!c->f.alive)
        c->state = ST_DEAD;
    next = table[c->state](c, v);
    c->state = next;
    if (c->energy < 0)
        c->energy = 0;
    if (c->energy < 3)
        c->f.hungry = 1;
    return next;
}
