#!/usr/bin/env python3
"""Lift a compiler pass to 32-bit C. usage: gen32.py PASS.EXE out.c
Unlifted instructions return 0 so an interpreter fallback can take them."""
import os, sys, struct
from capstone import Cs, CS_ARCH_X86, CS_MODE_32
from earlype import load, descend, relocated_targets, export_targets, is_standard

def image(path):
    """GEN_BASE (hex) lifts a relocatable module for that address instead of its preferred one"""
    at = os.environ.get('GEN_BASE')
    return load(path, int(at, 16) if at else None)

R32 = 'eax ecx edx ebx esp ebp esi edi'.split()
R16 = 'ax cx dx bx sp bp si di'.split()
R8 = 'al cl dl bl ah ch dh bh'.split()
from gen import CC
class No(Exception): pass

def reg(n):
    if n in R32: return f'c->g.r[{R32.index(n)}]'
    if n in R16: return f'c->g.x[{2*R16.index(n)}]'
    if n in R8: return f'c->g.b[{4*(R8.index(n)&3)+(R8.index(n)>>2)}]'
    raise No

def lift(i):
    ops, m = i.operands, i.mnemonic
    nxt = f'{(i.address+i.size)&0xffffffff:#x}u'
    go = f'c->eip={nxt};'
    def ea(o):
        seg = i.reg_name(o.mem.segment) if o.mem.segment else None
        if seg == 'gs': raise No
        p = [f'{o.mem.disp & 0xffffffff:#x}u']
        if seg == 'fs': p.append('FSBASE')                      # the thread block: exception chain and stack limits
        if o.mem.base: p.append(reg(i.reg_name(o.mem.base)))
        if o.mem.index: p.append(f'{reg(i.reg_name(o.mem.index))}*{o.mem.scale}u')
        return f'(uint32_t)({"+".join(p)})'
    def rd(o):
        if o.type == 2: return f'{o.imm & ((1<<(ops[0].size*8))-1):#x}u'
        if o.type == 1: return reg(i.reg_name(o.reg))
        if o.size not in (1, 2, 4): raise No                  # far pointers and other widths: interpreter
        return f'rd{o.size*8}(c,{ea(o)})'
    def wr(o, v):
        if o.type == 1: return f'{reg(i.reg_name(o.reg))}={v};'
        if o.size not in (1, 2, 4): raise No
        return f'wr{o.size*8}(c,{ea(o)},{v});'
    w = ops[0].size*8 if ops else 32
    op = i.opcode[0]
    if op in (0xa4,0xa5,0xaa,0xab,0xac,0xad,0xa6,0xa7,0xae,0xaf):      # string instructions
        pre = i.prefix
        if pre[3] == 0x67 or pre[1] not in (0, 0x26, 0x3e): raise No
        sz = 8 if not op & 1 else (16 if pre[2] == 0x66 else 32)
        kind = {0xa4:'movs',0xa6:'cmps',0xaa:'stos',0xac:'lods',0xae:'scas'}[op & 0xfe]
        rep = {0:0, 0xf3:1, 0xf2:2}[pre[0]]
        return f'str_{kind}{sz}(c,{rep});' + go
    if m == 'xchg': return f'{{uint32_t t={rd(ops[0])},u={rd(ops[1])};{wr(ops[0],"u")}{wr(ops[1],"t")}}}' + go
    if m == 'cld': return 'c->flags&=~DF;' + go
    if m == 'std': return 'c->flags|=DF;' + go
    if m in ('rol','ror','rcl','rcr'):
        return wr(ops[0], f'alu_{m}{w}(c,{rd(ops[0])},{rd(ops[1]) if len(ops)>1 else 1})') + go
    if m in ('mul','div','idiv') or (m == 'imul' and len(ops) == 1):
        v = rd(ops[0])
        if m in ('mul','imul'): return f'wide_{m}{w}(c,{v});' + go
        return f'if(!wide_{m}{w}(c,{v}))return 0;' + go        # divide faults go to the interpreter
    if m == 'mov': return wr(ops[0], rd(ops[1])) + go
    if m in ('movzx', 'movsx'):
        v = rd(ops[1])
        if m == 'movsx': v = f'(uint32_t)(int32_t)(int{ops[1].size*8}_t){v}'
        return wr(ops[0], v) + go
    if m == 'lea': return wr(ops[0], ea(ops[1])) + go
    if m in ('add','adc','sub','sbb','cmp','and','or','xor','test'):
        v = f'alu_{ {"cmp":"sub","test":"and"}.get(m,m)}{w}(c,{rd(ops[0])},{rd(ops[1])})'
        return (f'{v};' if m in ('cmp','test') else wr(ops[0], v)) + go
    if m in ('inc','dec','neg'): return wr(ops[0], f'alu_{m}{w}(c,{rd(ops[0])})') + go
    if m == 'not': return wr(ops[0], f'~{rd(ops[0])}') + go
    if m in ('shl','shr','sar'):
        return wr(ops[0], f'alu_{m}{w}(c,{rd(ops[0])},{rd(ops[1]) if len(ops)>1 else 1})') + go
    if m == 'push' and w == 32 or (m == 'push' and ops[0].type == 2): return f'{{uint32_t v={rd(ops[0])};push32(c,v);}}' + go
    if m == 'pop' and w == 32: return f'{{uint32_t v=pop32(c);{wr(ops[0],"v")}}}' + go
    if m == 'enter' and ops[1].imm == 0: return f'push32(c,c->g.r[5]);c->g.r[5]=c->g.r[4];c->g.r[4]-={ops[0].imm}u;' + go
    if m in ('wait', 'fwait'): return go                       # no unmasked FPU exceptions are pending in these tools
    if m in ('stc', 'clc', 'cmc'): return {'stc':'c->flags|=CF;', 'clc':'c->flags&=~CF;', 'cmc':'c->flags^=CF;'}[m] + go
    if m in ('loop', 'loope', 'loopne') and i.prefix[3] != 0x67:
        more = {'loop': '', 'loope': '&&(c->flags&ZF)', 'loopne': '&&!(c->flags&ZF)'}[m]
        return f'c->eip=(--c->g.r[1]{more})?{ops[0].imm:#x}u:{nxt};'
    if m == 'jecxz': return f'c->eip=c->g.r[1]?{nxt}:{ops[0].imm:#x}u;'
    if m == 'xlatb' and not i.prefix[1]: return 'c->g.b[0]=rd8(c,c->g.r[3]+c->g.b[0]);' + go
    if m == 'pushfd': return 'push32(c,(c->flags&0x240cd5u)|0x202u);' + go
    if m == 'leave': return 'c->g.r[4]=c->g.r[5];c->g.r[5]=pop32(c);' + go
    if m == 'cdq': return 'c->g.r[2]=(c->g.r[0]>>31)?0xffffffffu:0;' + go
    if m == 'cbw': return 'c->g.x[0]=(uint16_t)(int16_t)(int8_t)c->g.b[0];' + go
    if m == 'cwde': return 'c->g.r[0]=(uint32_t)(int32_t)(int16_t)c->g.x[0];' + go
    if m == 'nop': return go
    if m.startswith('set') and m[3:] in CC: return wr(ops[0], f'({CC[m[3:]]})?1:0') + go
    if m == 'imul' and len(ops) > 1:
        a, b = (ops[1], ops[2]) if len(ops) == 3 else (ops[0], ops[1])
        bv = f'{b.imm & 0xffffffff:#x}u' if b.type == 2 else rd(b)
        return wr(ops[0], f'alu_imul{w}(c,{rd(a)},{bv})') + go
    if m[0] == 'j' and m[1:] in CC: return f'c->eip={CC[m[1:]]}?{ops[0].imm:#x}u:{nxt};'
    if m == 'jmp' and i.opcode[0] != 0xea:
        return f'c->eip={ops[0].imm:#x}u;' if ops[0].type == 2 else f'c->eip={rd(ops[0])};'
    if m == 'call' and i.opcode[0] in (0xe8, 0xff):
        t = f'{ops[0].imm:#x}u' if ops[0].type == 2 else rd(ops[0])
        return f'{{uint32_t t={t};push32(c,{nxt});c->eip=t;}}'
    if m == 'ret': return 'c->eip=pop32(c);' + (f'c->g.r[4]+={ops[0].imm};' if ops else '')
    raise No

def overlay(path, profile, hottab, out):
    import json
    d, entry, base, secs, img = image(path)
    hot = {int(l.split()[0], 16) - base for l in open(hottab)}
    seen = {}
    text = open(profile).read()
    keys = json.loads(text) if text.lstrip().startswith('{') else text.split()
    for a in (int(k, 16) - base for k in keys):
        if a not in seen: seen.update(descend(a, secs, img, seen)[0])
    emit(base, img, {a: n for a, n in seen.items() if a not in hot}, out, 'step_cold')

def emit(base, img, seen, out, entry_name):
    """One switch case per instruction. With GEN_BLOCKS=1 straight-line cases fall through into each other, so a whole
    basic block runs per dispatch and the C compiler can drop flag results nobody reads. Without it every instruction
    returns, which is what difftest32 compares against the emulator one step at a time."""
    md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True
    blocks = os.environ.get('GEN_BLOCKS') == '1'
    lifted, bad, table = [], {}, []
    for a in sorted(seen):
        i = next(md.disasm(bytes(img[a:a+seen[a]]), base+a, 1))
        try:
            lifted.append((base+a, lift(i), base+a+i.size))
            table.append(f'{base+a:x} {bytes(i.bytes).hex()} {i.mnemonic}')
        except No: bad[i.mnemonic] = bad.get(i.mnemonic, 0)+1
    with open(out, 'w') as f:
        f.write('#include "rt32.h"\n')
        chunks = [lifted[k:k+1500] for k in range(0, len(lifted), 1500)]
        for n, ch in enumerate(chunks):
            f.write(f'static int s{n}(CPU*c){{switch(c->eip){{\n')
            for k, (at, code, nxt) in enumerate(ch):
                go = f'c->eip={nxt:#x}u;'
                if blocks:
                    if 'return 0;' in code: code = f'c->eip={at:#x}u;' + code      # the interpreter takes over here
                    if code.endswith(go) and k + 1 < len(ch) and ch[k+1][0] == nxt:
                        f.write(f'case {at:#x}u:{code[:-len(go)]}\n'); continue
                f.write(f'case {at:#x}u:{code}return 1;\n')
            f.write('default:return 0;}}\n')
        def search(lo, hi):
            if hi - lo == 1: return f'return s{lo}(c);'
            mid = (lo + hi) // 2
            return f'if(c->eip<={chunks[mid-1][-1][0]:#x}u){{{search(lo, mid)}}}{search(mid, hi)}'
        f.write(f'int {entry_name}(CPU*c){{' + (search(0, len(chunks)) if chunks else 'return 0;') + '}\n')
    with open(out + '.tab', 'w') as f: f.write('\n'.join(table))
    total = len(lifted)+sum(bad.values())
    print(f'{entry_name}: {len(lifted)}/{total} instructions; unlifted {dict(sorted(bad.items(), key=lambda x: -x[1])[:8])}')

def main(path, out, cover=None):
    d, entry, base, secs, img = image(path)
    rva, vs = next((r, v) for r, v, *_, f in secs if r <= entry < r+v)
    seen, funcs, *_ = descend(entry, secs, img)
    direct = len(seen)
    # Indirect targets: dwords anywhere in the image that point at a push-ebp prologue.
    seeds = [entry] + sorted(funcs)
    for off in range(0, len(img)-3):
        t = struct.unpack_from('<I', img, off)[0] - base
        if rva <= t < rva+vs and t not in seen and img[t:t+3] == b'\x55\x8b\xec': seeds.append(t)
    # A standard PE lists every absolute pointer in its relocation table: those into code find the functions that are only
    # reached through tables (Borland's compiler is full of them, often without a push-ebp prologue).
    seeds += [t for t in relocated_targets(d, base, img) if rva <= t < rva+vs]
    # A module's exports are entry points; only those in the code section (the others are data).
    if is_standard(path) and struct.unpack_from("<H", d, struct.unpack_from("<I", d, 0x3c)[0] + 22)[0] & 0x2000:   # a DLL
        seeds += [t for t in export_targets(d, img) if rva <= t < rva+vs]
    # GEN_POINTERS=1, for an image without relocations: any dword that points into the code is a possible entry. Extra
    # cases are harmless (each is the decoding of its own address, used only if control gets there).
    if os.environ.get('GEN_POINTERS') == '1' and not relocated_targets(d, base, img):
        seeds += [t for t in ((struct.unpack_from('<I', img, off)[0] - base) for off in range(len(img) - 3)) if rva <= t < rva+vs]
    for s in sorted(set(seeds)):
        if s not in seen:
            s_seen, f, *_ = descend(s, secs, img, seen); seen.update(s_seen); funcs |= f
    if cover:
        from covermap import executed
        _, hits = executed(path, cover)
        missed = sorted(hits - set(seen))
        for s in missed:
            if s not in seen:
                s_seen, f, *_ = descend(s, secs, img, seen); seen.update(s_seen); funcs |= f
        print(f'DOSBox coverage: {len(hits)} executed, {len(missed)} unknown to static analysis; total now {len(seen)}')
    emit(base, img, seen, out, 'step')

if __name__ == '__main__':
    if sys.argv[1] == '--overlay': overlay(*sys.argv[2:6])
    else: main(*sys.argv[1:4])
