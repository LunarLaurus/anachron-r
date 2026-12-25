#include "entity.h"

static struct entity pool[POOL];
static struct entity *free_head;
static int free_n;

void pool_init(void)
{
    int i;

    free_head = 0;
    free_n = 0;
    for (i = POOL - 1; i >= 0; i--) {
        pool[i].next = free_head;
        pool[i].prev = 0;
        free_head = &pool[i];
        free_n++;
    }
}

int pool_free_count(void)
{
    return free_n;
}

struct entity *pool_alloc(void)
{
    struct entity *e = free_head;

    if (e == 0) return 0;
    free_head = e->next;
    free_n--;
    e->next = 0;
    e->prev = 0;
    return e;
}

void pool_free(struct entity *e)
{
    e->next = free_head;
    free_head = e;
    free_n++;
}

void elist_init(struct elist *l)
{
    l->head = 0;
    l->tail = 0;
    l->count = 0;
}

void elist_push(struct elist *l, struct entity *e)
{
    e->prev = l->tail;
    e->next = 0;
    if (l->tail) l->tail->next = e; else {
        l->head = e;
    }
    l->tail = e;
    l->count++;
}

/* O(1) removal, which is the reason the links are intrusive. */
void elist_unlink(struct elist *l, struct entity *e)
{
    if (e->prev) e->prev->next = e->next; else {
        l->head = e->next;
    }
    if (e->next) e->next->prev = e->prev; else {
        l->tail = e->prev;
    }
    e->next = 0;
    e->prev = 0;
    l->count--;
}

/* Reflecting bounce: a unit that would leave the field turns round. */
static int reflect(int *p, int *v, int size)
{
    if (*p < 0) {
        *p = -*p;
        *v = -*v;
        return 1;
    }
    if (*p >= size) {
        *p = 2 * (size - 1) - *p;
        *v = -*v;
        return 1;
    }
    return 0;
}

static void move_one(struct entity *e)
{
    e->x += e->vx;
    e->y += e->vy;
    e->bounces += reflect(&e->x, &e->vx, EW);
    e->bounces += reflect(&e->y, &e->vy, EH);
}

/* Three passes: move, fight, then remove the dead. Removal goes last so
   that no list walk is ever left holding a freed node. */
void world_tick(struct elist *l, long *kills)
{
    struct entity *a, *b, *nx;

    for (a = l->head; a; a = a->next) move_one(a);
    for (a = l->head; a; a = a->next) {
        for (b = a->next; b; b = b->next) {
            if (a->team != b->team && a->x - b->x <= 1 && b->x - a->x <= 1
                && a->y - b->y <= 1 && b->y - a->y <= 1) {
                a->hp -= 3;
                b->hp -= 3;
            }
        }
    }
    for (a = l->head; a; a = nx) {
        nx = a->next;
        if (a->hp <= 0) {
            if (a->on_death) a->on_death(a);
            elist_unlink(l, a);
            pool_free(a);
            (*kills)++;
        }
    }
}
