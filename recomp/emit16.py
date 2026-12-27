#!/usr/bin/env python3
"""Turn a database of executed 16-bit instructions into C99 for native/dos16.c. No patched DOSBox needed: the native
host writes the database (DOS16_PROFILE) while it interprets.
usage: emit16.py DB OUT.c        DB lines: "<segment:ip, 8 hex digits> <bytes in hex>", segments relative to the load
segment; bytes beyond the first instruction are ignored. Every generated case checks the instruction bytes first, so
relocated, unpacked or overwritten code falls back to the interpreter. (A port of dosbox-genc/genc.inl.)"""
import sys, collections
import capstone
from capstone import x86_const as X

class No(Exception): pass
# Protected-mode code of a DPMI client (native/dpmi16.h) is recorded under this pseudo-segment with its offset alone: an
# instruction means the same in every segment, and each case checks the bytes it finds at CS:IP before it runs.
PM = 0xffff
OK = set('ax cx dx bx sp bp si di al cl dl bl ah ch dh bh es cs ss ds'.split())
CC = [('o', 'F(OF)'), ('no', '!F(OF)'), ('b', 'F(CF)'), ('ae', '!F(CF)'), ('e', 'F(ZF)'), ('ne', '!F(ZF)'),
      ('be', '(F(CF)||F(ZF))'), ('a', '!(F(CF)||F(ZF))'), ('s', 'F(SF)'), ('ns', '!F(SF)'), ('p', 'F(PF)'), ('np', '!F(PF)'),
      ('l', '(F(SF)!=F(OF))'), ('ge', '(F(SF)==F(OF))'), ('le', '(F(ZF)||F(SF)!=F(OF))'), ('g', '(!F(ZF)&&F(SF)==F(OF))')]

def body(i, pm=False):
    """the C for one instruction. In protected mode an instruction that loads DS, ES or SS is left to the interpreter,
    which loads the descriptor and takes the fault if the segment is not there, and so is a far transfer to a segment
    that is not present (Borland's loader brings it in from the fault)."""
    if pm and (i.opcode[0] in (0x07, 0x17, 0x1f, 0x8e, 0xc4, 0xc5)): raise No
    present = lambda g: 'if(!pm_present(c,%s))return 0;' % g if pm else ''
    op = i.operands
    def reg(r):
        n = i.reg_name(r)
        if n in OK: return 'c->' + n
        raise No
    def ea(o):
        s = ''
        if o.mem.base: s += reg(o.mem.base) + '+'
        if o.mem.index: s += reg(o.mem.index) + '+'
        return '(uint16_t)(%s%u)' % (s, o.mem.disp & 0xffff)
    def seg(o):
        if o.mem.segment: return reg(o.mem.segment)
        return 'c->ss' if o.mem.base == X.X86_REG_BP else 'c->ds'
    def rd(o):
        if o.size > 2: raise No
        if o.type == X.X86_OP_IMM: return '%u' % (o.imm & (0xff if op[0].size == 1 else 0xffff))
        if o.type == X.X86_OP_REG: return reg(o.reg)
        return 'rd%d(c,%s,%s)' % (o.size * 8, seg(o), ea(o))
    def wr(o, v):
        if o.size > 2: raise No
        if o.type == X.X86_OP_REG: return '%s=%s;' % (reg(o.reg), v)
        return 'wr%d(c,%s,%s,%s);' % (o.size * 8, seg(o), ea(o), v)
    m = i.mnemonic
    nxt = (i.address + i.size) & 0xffff
    go = 'c->ip=%u;' % nxt
    w = op[0].size * 8 if op else 16
    oc = i.opcode[0]
    b = bytes(i.bytes)
    if i.prefix[2] == 0x66 or i.prefix[3] == 0x67: raise No
    override = {0x26: 'c->es', 0x2e: 'c->cs', 0x36: 'c->ss'}.get(i.prefix[1], 'c->ds')
    if 0xa4 <= oc <= 0xaf and oc not in (0xa8, 0xa9):                       # string instructions
        kind = {0xa4: 'movs', 0xa6: 'cmps', 0xaa: 'stos', 0xac: 'lods'}.get(oc & 0xfe, 'scas')
        rep = 1 if i.prefix[0] == 0xf3 else 2 if i.prefix[0] == 0xf2 else 0
        return 'str_%s%d(c,%s,%d);' % (kind, 16 if oc & 1 else 8, override, rep) + go
    m = m.rsplit(' ', 1)[-1]
    if m == 'mov': return wr(op[0], rd(op[1])) + go
    if m == 'xchg': return '{uint16_t t=%s,u=%s;%s%s}' % (rd(op[0]), rd(op[1]), wr(op[0], 'u'), wr(op[1], 't')) + go
    if m == 'lea': return wr(op[0], ea(op[1])) + go
    if m in ('les', 'lds'):
        return '{uint16_t a=%s,s=%s;%sc->%s=rd16(c,s,(uint16_t)(a+2));}' % (ea(op[1]), seg(op[1]), wr(op[0], 'rd16(c,s,a)'), m[1:]) + go
    if m in ('add', 'adc', 'sub', 'sbb', 'cmp', 'and', 'or', 'xor', 'test'):
        a = 'sub' if m == 'cmp' else 'and' if m == 'test' else m
        v = 'alu_%s%d(c,%s,%s)' % (a, w, rd(op[0]), rd(op[1]))
        return (v + ';' if m in ('cmp', 'test') else wr(op[0], v)) + go
    if m in ('inc', 'dec', 'neg'): return wr(op[0], 'alu_%s%d(c,%s)' % (m, w, rd(op[0]))) + go
    if m == 'not': return wr(op[0], '~' + rd(op[0])) + go
    if m in ('shl', 'sal', 'shr', 'sar', 'rol', 'ror', 'rcl', 'rcr'):
        if m == 'sal': m = 'shl'
        return wr(op[0], 'alu_%s%d(c,%s,%s)' % (m, w, rd(op[0]), rd(op[1]) if len(op) > 1 else '1')) + go
    if m == 'mul' or (m == 'imul' and len(op) == 1): return 'wide_%s%d(c,%s);' % (m, w, rd(op[0])) + go
    if m in ('div', 'idiv'): return 'if(!wide_%s%d(c,%s))return 0;' % (m, w, rd(op[0])) + go
    if m == 'push': return '{uint16_t v=%s;push(c,v);}' % rd(op[0]) + go
    if m == 'pop': return '{uint16_t v=pop(c);%s}' % wr(op[0], 'v') + go
    if m == 'pushf': return 'push(c,c->flags);' + go
    if oc == 0x98: return 'c->ax=(uint16_t)(int16_t)(int8_t)c->al;' + go
    if oc == 0x99: return 'c->dx=(c->ax&0x8000)?0xffff:0;' + go
    if oc == 0xc9: return 'c->sp=c->bp;c->bp=pop(c);' + go
    if oc == 0xc8:                                                          # enter size,0
        if b[-1]: raise No
        return 'push(c,c->bp);c->bp=c->sp;c->sp-=%u;' % (b[-3] | b[-2] << 8) + go
    if oc == 0x9d: return 'c->flags=(uint16_t)((pop(c)&0x0fd5)|2%s);' % ('|(c->flags&0x3000)' if pm else '') + go       # IOPL stays
    if oc == 0x9e: return 'c->flags=(uint16_t)((c->flags&0xff00)|(c->ah&0xd5)|2);' + go
    if oc == 0x9f: return 'c->ah=(uint8_t)(c->flags|2);' + go
    if oc == 0xfa: return 'c->flags&=~IF;' + go
    if oc == 0xfb: return 'c->flags|=IF;' + go
    modreg = (i.modrm >> 3) & 7
    far_indirect = oc == 0xff and modreg in (3, 5)
    if oc in (0x9a, 0xea):                                                  # direct far call/jump
        off, sg = b[-4] | b[-3] << 8, b[-2] | b[-1] << 8
        return present('%u' % sg) + ('push(c,c->cs);push(c,%u);' % nxt if oc == 0x9a else '') + 'c->cs=%u;c->ip=%u;' % (sg, off)
    if far_indirect:
        a = '{uint16_t a=%s,s=%s;uint16_t o=rd16(c,s,a),g=rd16(c,s,(uint16_t)(a+2));' % (ea(op[0]), seg(op[0]))
        return a + present('g') + ('push(c,c->cs);push(c,%u);' % nxt if modreg == 3 else '') + 'c->cs=g;c->ip=o;}'
    simple = {'clc': 'c->flags&=~CF;', 'stc': 'c->flags|=CF;', 'cmc': 'c->flags^=CF;', 'cld': 'c->flags&=~DF;', 'std': 'c->flags|=DF;', 'nop': ''}
    if m in simple: return simple[m] + go
    if oc == 0xd7: return 'c->al=rd8(c,%s,(uint16_t)(c->bx+c->al));' % override + go
    target = op[0].imm & 0xffff if op and op[0].type == X.X86_OP_IMM else 0
    if m[0] == 'j':
        for name, cond in CC:
            if m[1:] == name: return 'c->ip=%s?%u:%u;' % (cond, target, nxt)
    if m == 'jcxz': return 'c->ip=c->cx==0?%u:%u;' % (target, nxt)
    if m == 'loop': return 'c->ip=--c->cx?%u:%u;' % (target, nxt)
    if m == 'loope': return 'c->ip=(--c->cx&&F(ZF))?%u:%u;' % (target, nxt)
    if m == 'loopne': return 'c->ip=(--c->cx&&!F(ZF))?%u:%u;' % (target, nxt)
    if m in ('jmp', 'ljmp') and oc != 0xea:
        return 'c->ip=%u;' % target if op[0].type == X.X86_OP_IMM else 'c->ip=%s;' % rd(op[0])
    if m == 'call' and oc in (0xe8, 0xff):
        t = '%u' % target if op[0].type == X.X86_OP_IMM else rd(op[0])
        return '{uint16_t t=%s;push(c,%u);c->ip=t;}' % (t, nxt)
    if m in ('ret', 'retf'):
        return (present('rd16(c,c->ss,(uint16_t)(c->sp+2))') if m == 'retf' else '') + 'c->ip=pop(c);' + ('c->cs=pop(c);' if m == 'retf' else '') + ('c->sp+=%u;' % op[0].imm if op else '')
    raise No

def load(path):
    """{(key, first instruction's bytes)} from a database or profile"""
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_16); md.detail = True
    out = {}
    for line in open(path):
        f = line.split()
        if len(f) != 2: continue
        key, raw = int(f[0], 16), bytes.fromhex(f[1])
        i = next(md.disasm(raw, key & 0xffff, 1), None)
        out[(key, bytes(i.bytes) if i else raw)] = i
    return out

def emit(db, out, pm=False):
    """db (or, for protected mode, a list of them) into C. Real-mode and protected-mode records live side by side."""
    seen = {}
    for one in db if isinstance(db, list) else [db]: seen.update(load(one))
    seen = {k: v for k, v in seen.items() if (k[0] >> 16 == PM) == pm}
    cases, missed, lifted = collections.defaultdict(str), collections.Counter(), 0
    for (key, raw), i in sorted(seen.items(), key=lambda e: e[0]):
        if i is None: missed['?'] += 1; continue
        try:
            text = body(i, pm)
        except No:
            missed[i.mnemonic] += 1; continue
        cases[key] += 'if(is(c,"%s",%d)){ /* %s %s */ %sreturn 1;}' % (''.join('\\x%02x' % x for x in raw), len(raw), i.mnemonic, i.op_str, text)
        lifted += 1
    v = sorted(cases.items())
    with open(out, 'w') as f:
        f.write('/* generated by recomp/emit16.py from %u executed instructions */\n#include <string.h>\n' % len(seen)
                + ('#define RT_PM\n' if pm else '') + '#include "rt.h"\n'
                'static int is(CPU*c,const char*b,int n){c->touched=0;return !memcmp(c->mem+lin_at(c->cs,c->ip),b,(size_t)n);}\n')
        chunks = [v[n:n + 1500] for n in range(0, len(v), 1500)]
        for n, chunk in enumerate(chunks):
            f.write('static int s%u(CPU*c,uint32_t k){switch(k){\n' % n)
            for key, text in chunk: f.write('case 0x%08xu:%s break;\n' % (key, text))
            f.write('}return 0;}\n')
        key = '0x%04x0000u' % PM if pm else '(uint32_t)(uint16_t)(c->cs-load)<<16'
        f.write('int step16(CPU*c,uint16_t load){uint32_t k=%s|c->ip;(void)k;(void)load;\n' % key)
        for n, chunk in enumerate(chunks): f.write('if(k<=0x%08xu)return s%u(c,k);\n' % (chunk[-1][0], n))
        f.write('return 0;}\n')
    return lifted, len(seen), missed

if __name__ == '__main__':
    if len(sys.argv) != 3: sys.exit(__doc__)
    lifted, total, missed = emit(sys.argv[1], sys.argv[2])
    print('emit16: %u of %u instructions lifted to %s; not lifted:' % (lifted, total, sys.argv[2]), ' '.join('%s:%d' % e for e in sorted(missed.items())))
