/* Replay register-only instructions: trace line N -> generated C -> compare with line N+1. */
#include <stdio.h>
#include <string.h>
#include "rt.h"
int step_0412(CPU*);
static uint8_t mem[0x110000];
#include "undef.h"
static int parse(const char*l,CPU*c){unsigned v[14];
 if(sscanf(l,"%x:%x ax=%x bx=%x cx=%x dx=%x si=%x di=%x bp=%x sp=%x ds=%x es=%x ss=%x fl=%x",v,v+1,v+2,v+3,v+4,v+5,v+6,v+7,v+8,v+9,v+10,v+11,v+12,v+13)!=14)return 0;
 memset(c,0,sizeof*c);c->cs=v[0];c->ip=v[1];c->ax=v[2];c->bx=v[3];c->cx=v[4];c->dx=v[5];c->si=v[6];c->di=v[7];c->bp=v[8];c->sp=v[9];c->ds=v[10];c->es=v[11];c->ss=v[12];c->flags=v[13];c->mem=mem;return 1;}
int main(void){char a[512],b[512];CPU c,n;long tested=0,fail=0,memskip=0,unl=0;
 if(!fgets(a,sizeof a,stdin))return 2;
 while(fgets(b,sizeof b,stdin)){
  if(parse(a,&c)&&parse(b,&n)&&c.cs==0x0412){uint16_t ip=c.ip;
   if(!step_0412(&c))unl++;else if(c.touched)memskip++;
   else if(n.cs==c.cs){tested++;int m=CF|PF|ZF|SF|OF|DF; if(multishift(ip))m&=~OF;
    if(c.ax!=n.ax||c.bx!=n.bx||c.cx!=n.cx||c.dx!=n.dx||c.si!=n.si||c.di!=n.di||c.bp!=n.bp||c.sp!=n.sp||c.ds!=n.ds||c.es!=n.es||c.ss!=n.ss||c.ip!=n.ip||((c.flags^n.flags)&m)){
     if(fail++<8)printf("FAIL ip=%04x\n  got  ip=%04x ax=%04x cx=%04x fl=%04x\n  want ip=%04x ax=%04x cx=%04x fl=%04x\n",ip,c.ip,c.ax,c.cx,c.flags&m,n.ip,n.ax,n.cx,n.flags&m);}}}
  strcpy(a,b);}
 printf("register-only steps tested=%ld failed=%ld; skipped (memory)=%ld; not lifted=%ld\n",tested,fail,memskip,unl);return fail!=0;}
