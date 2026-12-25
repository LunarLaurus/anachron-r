/* Entity pool with intrusive doubly linked lists, and a unit update loop
   that moves, fights and removes the dead. */
#ifndef ENTITY_H
#define ENTITY_H

#define EW 40
#define EH 20
#define POOL 64

struct entity;
typedef void (*death_fn)(struct entity *e);

struct entity {
    struct entity *next;
    struct entity *prev;
    int id;
    int x, y, vx, vy, hp, bounces;
    unsigned int team : 2;
    death_fn on_death;
};

struct elist {
    struct entity *head, *tail;
    int count;
};

void pool_init(void);
int pool_free_count(void);
struct entity *pool_alloc(void);
void pool_free(struct entity *e);
void elist_init(struct elist *l);
void elist_push(struct elist *l, struct entity *e);
void elist_unlink(struct elist *l, struct entity *e);
void world_tick(struct elist *l, long *kills);

#endif
