/* Ant colony on a small grid: scent is laid by carrying ants, spread by a
   neighbour average, and fades each tick. */
#ifndef COLONY_H
#define COLONY_H

#define GW 32
#define GH 24
#define NANTS 40
#define NEST_X 16
#define NEST_Y 12

enum mode { SEARCH, CARRY, REST };

struct ant {
    int x;
    int y;
    enum mode state;
};

struct world {
    unsigned char scent[GW * GH];
    unsigned char spare[GW * GH];
    unsigned char food[GW * GH];
    struct ant ants[NANTS];
    long picked;
    long delivered;
    unsigned long rng;
};

void diffuse(unsigned char *dst, const unsigned char *src);
void world_init(struct world *w, unsigned long seed);
void world_step(struct world *w);
long food_total(const unsigned char *food);
long carried_total(const struct world *w);
unsigned long grid_hash(const unsigned char *g, int n);

#endif
