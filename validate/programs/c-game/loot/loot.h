/* Seeded generator, dice distributions and weighted loot selection. */
#ifndef LOOT_H
#define LOOT_H

#define MAX_DICE_SUM 64

struct drop {
    int item;
    int weight;
    long rarity;
};

void xs_seed(unsigned long s);
unsigned long xs_next(void);
int xs_range(int n);
void dice_ways(long *ways, int count, int sides);
int dice_roll(int count, int sides);
int table_total(const struct drop *tab, int n);
int pick(const struct drop *tab, int n, int roll);
long rarity_bonus(long rarity);

#endif
