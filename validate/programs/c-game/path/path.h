/* A* and plain Dijkstra on a grid of movement costs. Cost 0 marks a wall. */
#ifndef PATH_H
#define PATH_H

#define PW 24
#define PH 16
#define PN (PW * PH)

struct grid {
    unsigned char cost[PN];
};

/* Returns 1 and fills path[0..*plen-1] from start to goal when reachable.
   use_h = 1 gives A* with the Manhattan heuristic, 0 gives Dijkstra. */
int find_path(const struct grid *g, int start, int goal, int use_h,
              int *path, int *plen, long *total);

#endif
