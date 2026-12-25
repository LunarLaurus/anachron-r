#include "rt.h"
int step16(CPU*,uint16_t);
/* run generated code until an instruction it does not have; returns the number executed */
long run16(CPU*c,uint16_t load,long max){long n=0;while(n<max&&step16(c,load))n++;return n;}
int one16(CPU*c,uint16_t load){return step16(c,load);}
