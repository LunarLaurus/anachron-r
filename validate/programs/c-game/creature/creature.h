/* Creature behaviour: one handler per state, chosen through a table of
   function pointers. Status is kept in bit-fields. */
#ifndef CREATURE_H
#define CREATURE_H

#define CW 20
#define CH 12

enum cstate {
    ST_IDLE, ST_WANDER, ST_EAT, ST_FLEE, ST_ATTACK, ST_SLEEP, ST_DEAD, ST_COUNT
};

struct cflags {
    unsigned int alive : 1, hungry : 1, angry : 1, fled : 1, kind : 3;
};

struct creature {
    int x, y, hp, energy, state;
    struct cflags f;
};

/* What a creature senses this tick, filled in by the caller. */
struct view {
    int enemy_dist;
    int food_near;
    struct creature *foe;
};

void creature_seed(unsigned long s);
int creature_tick(struct creature *c, struct view *v);

#endif
