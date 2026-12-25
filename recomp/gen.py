#!/usr/bin/env python3
"""Lift covered 16-bit instructions to C. Unsupported ones return 0 (interpreter fallback).
usage: gen.py coverage.txt SEG out.c"""
import sys
from capstone import Cs, CS_ARCH_X86, CS_MODE_16
from capstone.x86 import X86_OP_REG, X86_OP_IMM, X86_OP_MEM

R16 = 'ax cx dx bx sp bp si di'.split()
R8 = 'al cl dl bl ah ch dh bh'.split()
SEG = 'es cs ss ds'.split()
CC = {'o':'F(OF)','no':'!F(OF)','b':'F(CF)','ae':'!F(CF)','e':'F(ZF)','ne':'!F(ZF)','be':'(F(CF)||F(ZF))',
      'a':'!(F(CF)||F(ZF))','s':'F(SF)','ns':'!F(SF)','p':'F(PF)','np':'!F(PF)','l':'(F(SF)!=F(OF))',
      'ge':'(F(SF)==F(OF))','le':'(F(ZF)||F(SF)!=F(OF))','g':'(!F(ZF)&&F(SF)==F(OF))'}

class No(Exception): pass

def lift(i):
    ops, m = i.operands, i.mnemonic
    nxt = (i.address + i.size) & 0xffff
    def name(r):
        n = i.reg_name(r)
        if n in R16 or n in SEG: return f'c->{n}'
        if n in R8: return f'c->{n}'
        raise No
    def ea(o):
        parts = [name(r) for r in (o.mem.base, o.mem.index) if r]
        parts.append(str(o.mem.disp & 0xffff))
        return f'(uint16_t)({"+".join(parts)})'
    def seg(o):
        if o.mem.segment: return name(o.mem.segment)
        return 'c->ss' if o.mem.base and i.reg_name(o.mem.base) == 'bp' else 'c->ds'
    def rd(o):
        if o.type == X86_OP_IMM: return str(o.imm & (0xff if ops[0].size == 1 else 0xffff))
        if o.type == X86_OP_REG: return name(o.reg)
        return f'rd{o.size*8}(c,{seg(o)},{ea(o)})'
    def wr(o, v):
        if o.type == X86_OP_REG: return f'{name(o.reg)}={v};'
        return f'wr{o.size*8}(c,{seg(o)},{ea(o)},{v});'
    w = ops[0].size * 8 if ops else 16
    go = f'c->ip={nxt};'
    if m == 'mov': return wr(ops[0], rd(ops[1])) + go
    if m == 'xchg': return f'{{uint16_t t={rd(ops[0])};{wr(ops[0], rd(ops[1]))}{wr(ops[1], "t")}}}' + go
    if m == 'lea': return wr(ops[0], ea(ops[1])) + go
    if m in ('les', 'lds'):
        o = ops[1]; a = ea(o); s = seg(o)
        return f'{{uint16_t a={a},s={s};{wr(ops[0], "rd16(c,s,a)")}c->{m[1:]}=rd16(c,s,(uint16_t)(a+2));}}' + go
    if m in ('add', 'adc', 'sub', 'sbb', 'cmp', 'and', 'or', 'xor', 'test'):
        v = f'alu_{ {"cmp":"sub","test":"and"}.get(m, m)}{w}(c,{rd(ops[0])},{rd(ops[1])})'
        return (f'{v};' if m in ('cmp', 'test') else wr(ops[0], v)) + go
    if m in ('inc', 'dec', 'neg'): return wr(ops[0], f'alu_{m}{w}(c,{rd(ops[0])})') + go
    if m == 'not': return wr(ops[0], f'~{rd(ops[0])}') + go
    if m in ('shl', 'shr', 'sar'):
        n = rd(ops[1]) if len(ops) > 1 else '1'
        return wr(ops[0], f'alu_{m}{w}(c,{rd(ops[0])},{n})') + go
    if m == 'push': return f'push(c,{rd(ops[0])});' + go
    if m == 'pop': return wr(ops[0], 'pop(c)') + go
    if m == 'cbw': return 'c->ax=(uint16_t)(int16_t)(int8_t)c->al;' + go
    if m == 'cwd': return 'c->dx=(c->ax&0x8000)?0xffff:0;' + go
    flag = {'clc':'c->flags&=~CF;','stc':'c->flags|=CF;','cld':'c->flags&=~DF;','std':'c->flags|=DF;',
            'cli':'c->flags&=~IF;','sti':'c->flags|=IF;','nop':''}
    if m in flag: return flag[m] + go
    if m[0] == 'j' and m[1:] in CC: return f'c->ip={CC[m[1:]]}?{ops[0].imm & 0xffff}:{nxt};'
    if m == 'jcxz': return f'c->ip=c->cx==0?{ops[0].imm & 0xffff}:{nxt};'
    if m == 'loop': return f'c->ip=--c->cx?{ops[0].imm & 0xffff}:{nxt};'
    if m == 'jmp' and i.opcode[0] != 0xea and not (i.opcode[0] == 0xff and (i.modrm >> 3) & 7 == 5):
        return f'c->ip={rd(ops[0]) if ops[0].type != X86_OP_IMM else ops[0].imm & 0xffff};'
    if m == 'call' and i.opcode[0] in (0xe8, 0xff) and not (i.opcode[0] == 0xff and (i.modrm >> 3) & 7 == 3):
        t = str(ops[0].imm & 0xffff) if ops[0].type == X86_OP_IMM else rd(ops[0])
        return f'{{uint16_t t={t};push(c,{nxt});c->ip=t;}}'
    if m in ('ret', 'retf'):
        extra = f'c->sp+={ops[0].imm};' if ops else ''
        far = 'c->cs=pop(c);' if m == 'retf' else ''
        return f'c->ip=pop(c);{far}{extra}'
    raise No

def main(cov, seg, out):
    md = Cs(CS_ARCH_X86, CS_MODE_16); md.detail = True
    cases, bad, multi = [], {}, []
    for line in open(cov):
        addr, hexb = line.split()
        s, ip = addr.split(':')
        if s != seg: continue
        ins = next(md.disasm(bytes.fromhex(hexb), int(ip, 16), 1), None)
        try:
            if ins is None: raise No
            body = lift(ins)
            if ins.mnemonic in ('shl','shr','sar') and len(ins.operands)>1 and not (ins.operands[1].type==X86_OP_IMM and ins.operands[1].imm==1) and ins.opcode[0] not in (0xd0,0xd1): multi.append(int(ip,16))
            cases.append(f'case 0x{int(ip,16):04x}: /* {ins.mnemonic} {ins.op_str} */ {body} return 1;')
        except No:
            k = ins.mnemonic if ins else '?'; bad[k] = bad.get(k, 0) + 1
    with open(out, 'w') as f:
        f.write('#include "rt.h"\nint step_%s(CPU *c){switch(c->ip){\n%s\ndefault: return 0;}}\n' % (seg, '\n'.join(sorted(cases))))
    open('undef.h','w').write('static int multishift(unsigned ip){switch(ip){%sreturn 1;} return 0;}\n' % ''.join(f'case {a}:' for a in multi))
    total = len(cases) + sum(bad.values())
    print(f'lifted {len(cases)}/{total}; fallback: {dict(sorted(bad.items(), key=lambda x:-x[1]))}')

if __name__ == '__main__': main(*sys.argv[1:4])
