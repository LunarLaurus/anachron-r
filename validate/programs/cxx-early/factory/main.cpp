/* corpus: monster classes with a static object count, a factory keyed by name, and a fixed skirmish
   exercises: static data members defined out of class, static member functions, arrays of function pointers as a registry, constructors and destructors that count live objects, virtual hit and strike, a dodge counter in a subclass
   needs: cxx-early
   bits: 16 32 */
#include <stdio.h>
#include <string.h>

class Monster {
protected:
    int hp;
    int power;
    static int alive;
public:
    Monster(int h, int p) : hp(h), power(p) { alive++; }
    virtual ~Monster() { alive--; }
    virtual const char *kind() const = 0;
    /* returns the damage actually taken, which may be less than offered */
    virtual int hit(int dmg)
    {
        if (dmg > hp)
            dmg = hp;
        hp -= dmg;
        return dmg;
    }
    virtual int strike() const { return power; }
    int health() const { return hp; }
    static int living() { return alive; }
};

int Monster::alive = 0;

class Goblin : public Monster {
public:
    Goblin(int level) : Monster(10 + 2 * level, 3 + level) {}
    const char *kind() const { return "goblin"; }
};

/* Armour removes a fixed amount from every blow, never below zero. */
class Troll : public Monster {
    int armour;
public:
    Troll(int level) : Monster(30 + 5 * level, 6 + level), armour(2 + level / 2) {}
    const char *kind() const { return "troll"; }
    int hit(int dmg) { return Monster::hit(dmg > armour ? dmg - armour : 0); }
};

/* A wisp dodges every third blow, so the third hit takes nothing. */
class Wisp : public Monster {
    int blows;
public:
    Wisp(int level) : Monster(8 + level, 4), blows(0) {}
    const char *kind() const { return "wisp"; }
    int hit(int dmg)
    {
        blows++;
        if (blows % 3 == 0)
            return 0;
        return Monster::hit(dmg);
    }
};

typedef Monster *(*Maker)(int level);

static Monster *make_goblin(int level) { return new Goblin(level); }
static Monster *make_troll(int level) { return new Troll(level); }
static Monster *make_wisp(int level) { return new Wisp(level); }

/* Names are registered once at start-up; nothing here depends on the order of static initialisation. */
class Factory {
    struct Entry {
        const char *name;
        Maker make;
    };
    static Entry table[8];
    static int entries;
public:
    static void add(const char *name, Maker m)
    {
        table[entries].name = name;
        table[entries].make = m;
        entries++;
    }
    static int count() { return entries; }
    static Monster *create(const char *name, int level);
};

Factory::Entry Factory::table[8];
int Factory::entries = 0;

Monster *Factory::create(const char *name, int level)
{
    int i;
    for (i = 0; i < entries; i++)
        if (strcmp(table[i].name, name) == 0)
            return table[i].make(level);
    return 0;
}

static int fails;

static void check(const char *what, long got, long want)
{
    printf("%-22s %ld (want %ld)%s\n", what, got, want, got == want ? "" : "  BAD");
    if (got != want)
        fails++;
}

/* Fixed damage schedule, so the skirmish is the same on every run and every word size. */
static const int blows[8] = { 4, 7, 2, 9, 5, 8, 3, 6 };
static const char *order[6] = { "troll", "goblin", "wisp", "goblin", "troll", "dragon" };

int main()
{
    Monster *party[6];
    Monster *spare;
    int n = 0;
    int i;
    int j;
    int k;
    int round;
    int dmg;
    int taken;
    int step = 0;
    int total = 0;
    int start_hp = 0;
    int end_hp = 0;
    int dead = 0;

    Factory::add("goblin", make_goblin);
    Factory::add("troll", make_troll);
    Factory::add("wisp", make_wisp);
    check("registered kinds", Factory::count(), 3);

    /* one troll at level 1 has armour 2, so a blow of 10 takes 8 */
    spare = Factory::create("troll", 1);
    check("armour of troll", spare->hit(10), 8);
    delete spare;
    check("living after delete", Monster::living(), 0);

    for (i = 0; i < 6; i++) {
        Monster *m = Factory::create(order[i], 1 + i % 3);
        if (m)
            party[n++] = m;
    }
    check("party size", n, 5);
    check("living after build", Monster::living(), 5);
    check("unknown kind", Factory::create("dragon", 1) == 0, 1);

    for (i = 0; i < n; i++) {
        start_hp += party[i]->health();
        printf("%d %-6s hp %2d strike %2d\n", i, party[i]->kind(), party[i]->health(), party[i]->strike());
    }
    check("start hp total", start_hp, 112L);

    for (round = 0; round < 3; round++) {
        for (i = 0; i < n; i++) {
            if (party[i]->health() == 0)
                continue;
            j = -1;
            for (k = 1; k < n && j < 0; k++)
                if (party[(i + k) % n]->health() > 0)
                    j = (i + k) % n;
            if (j < 0)
                break;
            dmg = party[i]->strike() + blows[step % 8];
            step++;
            taken = party[j]->hit(dmg);
            total += taken;
            printf("round %d %d %s hits %d %s for %d\n", round + 1, i, party[i]->kind(), j, party[j]->kind(), taken);
        }
    }

    for (i = 0; i < n; i++) {
        end_hp += party[i]->health();
        if (party[i]->health() == 0)
            dead++;
        printf("%d %-6s ends at %2d\n", i, party[i]->kind(), party[i]->health());
    }
    check("damage taken total", total, 83L);
    check("hp lost matches", start_hp - end_hp, (long)total);
    check("monsters dead", dead, 3L);

    for (i = 0; i < n; i++)
        delete party[i];
    check("living at end", Monster::living(), 0);

    printf("failures: %d\n", fails);
    return fails ? 1 : 0;
}
