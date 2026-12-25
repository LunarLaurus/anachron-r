/* corpus: shape hierarchy with double dispatch, an overlap matrix and area totals over a small scene
   exercises: abstract base with pure virtuals, two-level virtual dispatch, pointer loops over a class hierarchy, out-of-line virtual members in a second file
   needs: cxx-early
   bits: 16 32 */
#include <stdio.h>
#include <string.h>
#include "shape.h"

/* expected overlap rows: '-' is the diagonal, 'x' overlaps, '.' does not */
static const char want_rows[7][8] = {
    "-xxx..x", "x-.x..x", "x.-...x", "xx.-..x", "....-x.", "....x-.", "xxxx..-"
};

static const long want_area[7] = { 75L, 48L, 16L, 49L, 27L, 100L, 27L };

int main()
{
    Circle c0(0, 0, 5);
    Circle c1(8, 0, 4);
    Rect r2(-2, -2, 2, 2);
    Rect r3(3, 3, 10, 10);
    Circle c4(20, 20, 3);
    Rect r5(15, 15, 25, 25);
    Circle c6(5, 0, 3);     /* touches r2 exactly at one edge point, which counts as overlap */
    Shape *scene[7];
    char row[8];
    int i;
    int j;
    int hit;
    int fails;
    int yes;
    long total;

    scene[0] = &c0;
    scene[1] = &c1;
    scene[2] = &r2;
    scene[3] = &r3;
    scene[4] = &c4;
    scene[5] = &r5;
    scene[6] = &c6;

    fails = 0;
    yes = 0;
    total = 0L;
    for (i = 0; i < 7; i++) {
        long a = scene[i]->area();
        printf("%d %-6s area %3ld\n", i, scene[i]->name(), a);
        if (a != want_area[i]) {
            printf("  area BAD, wanted %ld\n", want_area[i]);
            fails++;
        }
        total += a;
    }
    printf("total area %ld\n", total);
    if (total != 342L)
        fails++;

    for (i = 0; i < 7; i++) {
        for (j = 0; j < 7; j++) {
            if (i == j) {
                row[j] = '-';
                continue;
            }
            hit = scene[i]->meets(*scene[j]);
            /* the relation must not depend on which shape is the receiver */
            if (hit != scene[j]->meets(*scene[i])) {
                printf("asymmetric pair %d %d\n", i, j);
                fails++;
            }
            if (hit && j > i)
                yes++;
            row[j] = hit ? 'x' : '.';
        }
        row[7] = '\0';
        printf("row %d %s", i, row);
        if (strcmp(row, want_rows[i]) != 0) {
            printf("  BAD, wanted %s", want_rows[i]);
            fails++;
        }
        printf("\n");
    }

    printf("overlapping pairs %d of 21\n", yes);
    if (yes != 9)
        fails++;

    printf("failures: %d\n", fails);
    return fails ? 1 : 0;
}
