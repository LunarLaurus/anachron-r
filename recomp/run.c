/* Native run loop: execute generated C until an API stub (1), unlifted code (0), the budget (2) or a wild jump (3). */
#include "rt32.h"
int step(CPU*);
int step_cold(CPU*);
static int go(CPU*c){return step(c)||step_cold(c);}
uint32_t ring[64]; unsigned ringn;
int run(CPU*c,long max,long*count){long n=0;int why=2;
 while(n<max){if(c->eip>=0x3f00000u){why=1;break;}if(c->eip<0x400000u){why=3;break;}
  ring[ringn++&63]=c->eip;c->nw=0;if(!go(c)){why=0;break;}n++;}
 *count+=n;return why;}
int one(CPU*c){c->nw=0;return go(c);}
