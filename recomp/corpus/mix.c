#include <stdio.h>
#include <string.h>
typedef struct { char name[16]; long score; int flags : 3; int live : 1; } Ent;
static Ent tab[8];
static long total(const Ent *e, int n) { long s = 0; while (n--) s += (e++)->score / 3; return s; }
int find(const char *k) { int i; for (i = 0; i < 8; i++) if (!strcmp(tab[i].name, k)) return i; return -1; }
double area(double r) { return 3.14159265 * r * r; }
unsigned rot(unsigned v, int n) { return (v << n) | (v >> (16 - n)); }
int sw(int x) { switch (x) { case 1: return 10; case 2: return 22; case 3: return 35; case 4: return 47; case 5: return 58; default: return -1; } }
int main(int argc, char **argv)
{
    int i;
    for (i = 0; i < 8; i++) { sprintf(tab[i].name, "n%d", i); tab[i].score = i * 100000L % 7777; tab[i].live = i & 1; }
    printf("%ld %d %f %u %d\n", total(tab, 8), find("n3"), area(2.5), rot(0x1234, argc), sw(argc));
    return 0;
}
