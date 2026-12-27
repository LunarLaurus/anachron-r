#include <stdint.h>
typedef struct {
  union { uint16_t w[4]; uint8_t b[8]; } g;
  uint16_t sp,bp,si,di,es,cs,ss,ds,ip,flags; uint8_t *mem; int touched;
} CPU;
#define ax g.w[0]
#define cx g.w[1]
#define dx g.w[2]
#define bx g.w[3]
#define al g.b[0]
#define cl g.b[2]
#define dl g.b[4]
#define bl g.b[6]
#define ah g.b[1]
#define ch g.b[3]
#define dh g.b[5]
#define bh g.b[7]
static inline int parity8(unsigned v){v&=0xff;v^=v>>4;v^=v>>2;v^=v>>1;return v&1;}
enum{CF=1,PF=4,AF=16,ZF=64,SF=128,IF=512,DF=1024,OF=2048};
#define F(x) ((c->flags&(x))!=0)
#ifdef RT_PM
#include <stdio.h>
#include <stdlib.h>
#include "pm_memtop.h"
/* a DPMI client's code: the base comes from the descriptor in the host's table (native/dpmi16.h). CPU.mem is all memory */
static inline const uint8_t *pm_desc(const CPU*c,uint16_t s){return c->mem+0x120000u+(s&~7u);}
static void pm_outside(uint16_t s,uint16_t o){fprintf(stderr,"unhandled DPMI: offset %04x outside the segment of selector %04x\n",o,s);exit(1);}
/* whether the descriptor's limit allows the offset, as the host's desc_room (native/dpmi16.h) */
static inline int pm_within(const uint8_t*d,uint16_t o){
  uint32_t lim=(uint32_t)d[0]|(uint32_t)d[1]<<8|(uint32_t)(d[6]&15)<<16;
  if(d[6]&0x80)lim=lim<<12|0xfff;
  return (d[5]&0x0c)==0x04?o>lim:o<=lim;}  /* expand-down data lies above its limit */
/* the address alone, for looking at the code bytes: cs:ip may be somewhere no lifted code is, such as a host stub */
static inline uint32_t lin_at(const CPU*c_,uint16_t s,uint16_t o){const uint8_t*d=pm_desc(c_,s);
  uint32_t a=((uint32_t)d[2]|(uint32_t)d[3]<<8|(uint32_t)d[4]<<16|(uint32_t)d[7]<<24)+o;
  return a<PM_MEMTOP?a:PM_MEMTOP;}  /* a hand-written LDT cannot point outside mem: everything higher lands on the padding */
static inline uint32_t lin(const CPU*c_,uint16_t s,uint16_t o){   /* the address of an access: the limit is checked */
  if(!pm_within(pm_desc(c_,s),o))pm_outside(s,o);
  return lin_at(c_,s,o);}
static inline int pm_present(const CPU*c,uint16_t s){return (s&4)&&(pm_desc(c,s)[5]&0x98)==0x98;}
#define lin(s,o) lin(c,s,o)
#define lin_at(s,o) lin_at(c,s,o)
#else
static inline uint32_t lin(uint16_t s,uint16_t o){return ((uint32_t)s<<4)+o;}  /* up to 10FFEFh: A20 on, no wrap, as the interpreter */
#define lin_at(s,o) lin(s,o)
#endif
static inline uint8_t rd8(CPU*c,uint16_t s,uint16_t o){c->touched=1;return c->mem[lin(s,o)];}
static inline uint16_t rd16(CPU*c,uint16_t s,uint16_t o){return rd8(c,s,o)|rd8(c,s,(uint16_t)(o+1))<<8;}
static inline void wr8(CPU*c,uint16_t s,uint16_t o,uint8_t v){c->touched=1;c->mem[lin(s,o)]=v;}
static inline void wr16(CPU*c,uint16_t s,uint16_t o,uint16_t v){wr8(c,s,o,v);wr8(c,s,(uint16_t)(o+1),v>>8);}
static inline void push(CPU*c,uint16_t v){c->sp-=2;wr16(c,c->ss,c->sp,v);}
static inline uint16_t pop(CPU*c){uint16_t v=rd16(c,c->ss,c->sp);c->sp+=2;return v;}
static inline void setf(CPU*c,int f,int on){if(on)c->flags|=f;else c->flags&=~f;}
static inline void szp(CPU*c,uint32_t r,int w){uint32_t m=(1u<<w)-1;setf(c,ZF,!(r&m));setf(c,SF,(r>>(w-1))&1);
  setf(c,PF,!parity8(r));}
#define ALU(w) \
static inline uint##w##_t addc##w(CPU*c,uint32_t a,uint32_t b,int ci){uint32_t r=a+b+ci;szp(c,r,w);setf(c,CF,r>>w&1); \
  setf(c,AF,(a^b^r)&16);setf(c,OF,(~(a^b)&(a^r))>>(w-1)&1);return r;} \
static inline uint##w##_t subb##w(CPU*c,uint32_t a,uint32_t b,int bi){uint32_t r=a-b-bi;szp(c,r,w);setf(c,CF,a<b+bi); \
  setf(c,AF,(a^b^r)&16);setf(c,OF,((a^b)&(a^r))>>(w-1)&1);return r;} \
static inline uint##w##_t logic##w(CPU*c,uint32_t r){szp(c,r,w);c->flags&=~(CF|OF|AF);return r;} \
static inline uint##w##_t alu_add##w(CPU*c,uint##w##_t a,uint##w##_t b){return addc##w(c,a,b,0);} \
static inline uint##w##_t alu_adc##w(CPU*c,uint##w##_t a,uint##w##_t b){return addc##w(c,a,b,F(CF));} \
static inline uint##w##_t alu_sub##w(CPU*c,uint##w##_t a,uint##w##_t b){return subb##w(c,a,b,0);} \
static inline uint##w##_t alu_sbb##w(CPU*c,uint##w##_t a,uint##w##_t b){return subb##w(c,a,b,F(CF));} \
static inline uint##w##_t alu_and##w(CPU*c,uint##w##_t a,uint##w##_t b){return logic##w(c,a&b);} \
static inline uint##w##_t alu_or##w(CPU*c,uint##w##_t a,uint##w##_t b){return logic##w(c,a|b);} \
static inline uint##w##_t alu_xor##w(CPU*c,uint##w##_t a,uint##w##_t b){return logic##w(c,a^b);} \
static inline uint##w##_t alu_inc##w(CPU*c,uint##w##_t a){int k=F(CF);uint##w##_t r=addc##w(c,a,1,0);setf(c,CF,k);return r;} \
static inline uint##w##_t alu_dec##w(CPU*c,uint##w##_t a){int k=F(CF);uint##w##_t r=subb##w(c,a,1,0);setf(c,CF,k);return r;} \
static inline uint##w##_t alu_neg##w(CPU*c,uint##w##_t a){return subb##w(c,0,a,0);} \
static inline uint##w##_t alu_shl##w(CPU*c,uint##w##_t a,uint8_t n){n&=31;if(!n)return a;uint64_t r=(uint64_t)a<<n;szp(c,r,w); \
  setf(c,CF,r>>w&1);setf(c,OF,((r>>(w-1))^(r>>w))&1);return r;} \
static inline uint##w##_t alu_shr##w(CPU*c,uint##w##_t a,uint8_t n){n&=31;if(!n)return a;uint32_t r=(uint32_t)a>>n;szp(c,r,w); \
  setf(c,CF,(uint32_t)a>>(n-1)&1);setf(c,OF,a>>(w-1)&1);return r;} \
static inline uint##w##_t alu_sar##w(CPU*c,uint##w##_t a,uint8_t n){n&=31;if(!n)return a;int32_t s=(int##w##_t)a;uint32_t r=s>>n;szp(c,r,w); \
  setf(c,CF,s>>(n-1)&1);setf(c,OF,0);return r;}
ALU(8) ALU(16)
/* rotates, multiply/divide and string instructions */
#define ROT(w) \
static inline uint##w##_t alu_rol##w(CPU*c,uint##w##_t a,uint8_t n){n&=31;if(!n)return a;unsigned k=n%w;uint##w##_t r=k?(uint##w##_t)((a<<k)|(a>>(w-k))):a; \
  setf(c,CF,r&1);setf(c,OF,((r>>(w-1))^r)&1);return r;} \
static inline uint##w##_t alu_ror##w(CPU*c,uint##w##_t a,uint8_t n){n&=31;if(!n)return a;unsigned k=n%w;uint##w##_t r=k?(uint##w##_t)((a>>k)|(a<<(w-k))):a; \
  setf(c,CF,(r>>(w-1))&1);setf(c,OF,((r>>(w-1))^(r>>(w-2)))&1);return r;} \
static inline uint##w##_t alu_rcl##w(CPU*c,uint##w##_t r,uint8_t n){n&=31;n%=w+1;while(n--){int o=(r>>(w-1))&1;r=(uint##w##_t)((r<<1)|F(CF));setf(c,CF,o);} \
  setf(c,OF,((r>>(w-1))&1)^F(CF));return r;} \
static inline uint##w##_t alu_rcr##w(CPU*c,uint##w##_t r,uint8_t n){n&=31;n%=w+1;setf(c,OF,((r>>(w-1))&1)^F(CF));while(n--){int o=r&1; \
  r=(uint##w##_t)((r>>1)|((uint32_t)F(CF)<<(w-1)));setf(c,CF,o);}return r;}
ROT(8) ROT(16)
static inline void flags_cfof(CPU*c,int on){setf(c,CF,on);setf(c,OF,on);}
static inline void wide_mul8(CPU*c,uint8_t v){c->ax=(uint16_t)(c->al*v);flags_cfof(c,c->ah!=0);}
static inline void wide_mul16(CPU*c,uint16_t v){uint32_t r=(uint32_t)c->ax*v;c->ax=(uint16_t)r;c->dx=(uint16_t)(r>>16);flags_cfof(c,c->dx!=0);}
static inline void wide_imul8(CPU*c,uint8_t v){int r=(int8_t)c->al*(int8_t)v;c->ax=(uint16_t)r;flags_cfof(c,r!=(int8_t)r);}
static inline void wide_imul16(CPU*c,uint16_t v){int32_t r=(int32_t)(int16_t)c->ax*(int16_t)v;c->ax=(uint16_t)r;c->dx=(uint16_t)((uint32_t)r>>16);flags_cfof(c,r!=(int16_t)r);}
static inline int wide_div8(CPU*c,uint8_t v){unsigned q;if(!v)return 0;q=c->ax/v;if(q>255)return 0;c->ax=(uint16_t)(q|(c->ax%v)<<8);return 1;}
static inline int wide_div16(CPU*c,uint16_t v){uint32_t a=(uint32_t)c->dx<<16|c->ax,q;if(!v)return 0;q=a/v;if(q>65535)return 0;c->ax=(uint16_t)q;c->dx=(uint16_t)(a%v);return 1;}
static inline int wide_idiv8(CPU*c,uint8_t v){int a=(int16_t)c->ax,d=(int8_t)v,q;if(!d)return 0;q=a/d;if(q<-128||q>127)return 0;c->ax=(uint16_t)((q&255)|((a%d)&255)<<8);return 1;}
static inline int wide_idiv16(CPU*c,uint16_t v){int64_t a=(int32_t)((uint32_t)c->dx<<16|c->ax),d=(int16_t)v,q;if(!d)return 0;q=a/d;if(q<-32768||q>32767)return 0;c->ax=(uint16_t)q;c->dx=(uint16_t)(a%d);return 1;}
/* rep: 0 none, 1 rep/repe, 2 repne. The source segment may be overridden; the destination is ES. */
#define STR(w) \
static inline void str_movs##w(CPU*c,uint16_t s,int rep){int d=F(DF)?-(w/8):w/8;while(!rep||c->cx){wr##w(c,c->es,c->di,rd##w(c,s,c->si)); \
  c->si+=d;c->di+=d;if(!rep)break;c->cx--;}} \
static inline void str_stos##w(CPU*c,uint16_t s,int rep){int d=F(DF)?-(w/8):w/8;(void)s;while(!rep||c->cx){wr##w(c,c->es,c->di,(uint##w##_t)c->ax); \
  c->di+=d;if(!rep)break;c->cx--;}} \
static inline void str_lods##w(CPU*c,uint16_t s,int rep){int d=F(DF)?-(w/8):w/8;while(!rep||c->cx){uint##w##_t v=rd##w(c,s,c->si); \
  if(w==8)c->al=(uint8_t)v;else c->ax=v;c->si+=d;if(!rep)break;c->cx--;}} \
static inline void str_cmps##w(CPU*c,uint16_t s,int rep){int d=F(DF)?-(w/8):w/8;while(!rep||c->cx){alu_sub##w(c,rd##w(c,s,c->si),rd##w(c,c->es,c->di)); \
  c->si+=d;c->di+=d;if(!rep)break;c->cx--;if((rep==1)!=F(ZF))break;}} \
static inline void str_scas##w(CPU*c,uint16_t s,int rep){int d=F(DF)?-(w/8):w/8;(void)s;while(!rep||c->cx){alu_sub##w(c,(uint##w##_t)c->ax,rd##w(c,c->es,c->di)); \
  c->di+=d;if(!rep)break;c->cx--;if((rep==1)!=F(ZF))break;}}
STR(8) STR(16)
