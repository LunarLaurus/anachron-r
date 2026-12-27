#!/usr/bin/env python3
"""Seeded interface definitions for MIDL with /no_cpp: RPC interfaces, object interfaces (proxies and dlldata.c),
imported .idl files, .acf files and the code generation switches. There is no preprocessor: no #include, no #define. No
library blocks either. One job in ten holds an error MIDL reports. usage: midl_jobs.py OUT SEED COUNT"""
import os, random, sys

BASE = ['long', 'unsigned long', 'short', 'unsigned short', 'char', 'unsigned char', 'small', 'byte', 'boolean',
        'hyper', 'float', 'double', 'wchar_t', 'int', 'error_status_t']
INT = ['long', 'short', 'unsigned long', 'unsigned short']

def guid(rng):
    h = '%032x' % rng.getrandbits(128)
    return f'{h[:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:]}'

class Idl:
    """the type definitions of one file and the names it may use afterwards"""
    def __init__(self, rng, tag):
        self.rng, self.tag = rng, tag
        self.text, self.types, self.conformant, self.n = [], [], [], 0

    def name(self, stem):
        self.n += 1
        return f'{stem}{self.tag}{self.n}'

    def scalar(self):
        return self.rng.choice(BASE + self.types)

    def enum(self):
        t = self.name('E'); v = 0; items = []
        for k in range(self.rng.randint(1, 6)):
            v += self.rng.randint(1, 40); items.append(f'{t}_v{k}' + (f' = {v}' if self.rng.random() < .4 else ''))
        self.text.append(f'typedef {self.rng.choice(["", "[v1_enum] "])}enum {{ {", ".join(items)} }} {t};')
        self.types.append(t)

    def const(self):
        c = self.name('C')
        kind, value = self.rng.choice([('long', str(self.rng.randint(-10**6, 10**6))), ('short', str(self.rng.randint(0, 3000))),
                                       ('long', f'({self.rng.randint(1, 99)} << {self.rng.randint(1, 8)}) | 3'),
                                       ('char *', f'"text {self.rng.randint(0, 999)}"'), ('boolean', 'TRUE')])
        self.text.append(f'const {kind} {c} = {value};')

    def quote(self):
        self.text.append(f'cpp_quote("#define QUOTED_{self.tag}{self.rng.randint(0, 9999)} {self.rng.randint(0, 99)}")')

    def struct(self):
        rng, t = self.rng, self.name('S'); fields = []
        for k in range(rng.randint(1, 7)):
            f, roll = f'm{k}', rng.random()
            if roll < .5: fields.append(f'{self.scalar()} {f};')
            elif roll < .6: fields.append(f'{self.scalar()} {f}[{rng.randint(1, 20)}];')
            elif roll < .65: fields.append(f'{self.scalar()} {f}[{rng.randint(1, 5)}][{rng.randint(1, 5)}];')
            elif roll < .72: fields.append(f'[unique] {self.scalar()} *{f};')
            elif roll < .78: fields.append(f'[string, unique] {rng.choice(["char", "wchar_t"])} *{f};')
            elif roll < .82: fields.append(f'[string] char {f}[{rng.randint(2, 60)}];')
            elif roll < .92:
                size = f'{f}n'; fields.append(f'{rng.choice(INT)} {size};')
                fields.append(f'[size_is({size})] {self.scalar()} *{f};')
            else:
                size = f'{f}n'; fields.append(f'long {size};')
                fields.append(f'[length_is({size})] {self.scalar()} {f}[{rng.randint(4, 40)}];')
        if rng.random() < .25:                                    # a conformant array, last
            fields.append('long tail;'); fields.append(f'[size_is(tail)] {self.scalar()} rest[];')
            self.text.append(f'typedef struct tag{t} {{ {" ".join(fields)} }} {t};')
            self.conformant.append(t)
            return
        self.text.append(f'typedef struct tag{t} {{ {" ".join(fields)} }} {t};')
        self.types.append(t)

    def union(self):
        rng, t = self.rng, self.name('U')
        arms = [f'[case({k + 1})] {self.scalar()} a{k};' for k in range(rng.randint(1, 4))]
        if rng.random() < .5: arms.append(rng.choice(['[default] ;', f'[default] {self.scalar()} other;']))
        if rng.random() < .5:                                     # encapsulated
            body = ' '.join(a.replace('[case(', 'case ').replace(')]', ':', 1).replace('[default]', 'default:') for a in arms)
            self.text.append(f'typedef union {t}_u switch (long which) body {{ {body} }} {t};')
            self.types.append(t)
        else:
            self.text.append(f'typedef [switch_type(long)] union tag{t} {{ {" ".join(arms)} }} {t};')
            s = self.name('W')
            self.text.append(f'typedef struct tag{s} {{ long which; [switch_is(which)] {t} u; }} {s};')
            self.types.append(s)

    def alias(self):
        t = self.name('A')
        self.text.append(self.rng.choice([f'typedef {self.scalar()} {t};', f'typedef {self.scalar()} {t}[{self.rng.randint(1, 9)}];',
                                          f'typedef [ref] {self.scalar()} *{t};', f'typedef [string] wchar_t *{t};']))
        if '[' not in self.text[-1].split(t)[1] and '*' not in self.text[-1]: self.types.append(t)

    def transmit(self):
        t, w = self.name('X'), self.name('Y')
        attr = self.rng.choice(['transmit_as', 'wire_marshal'])
        if attr == 'transmit_as': self.text.append(f'typedef struct tag{w} {{ long a; long b; }} {w};\ntypedef [transmit_as({w})] struct tag{t} {{ long q; }} {t};')
        else: self.text.append(f'typedef struct tag{w} {{ long a; short b; }} *{w};\ntypedef [wire_marshal({w})] void *{t};')
        self.types.append(t)

    def define(self, many):
        makers = [self.enum, self.const, self.struct, self.struct, self.struct, self.union, self.alias, self.quote]
        for _ in range(many): self.rng.choice(makers)()
        if self.rng.random() < .12: self.transmit()

    def param(self, k):
        """one parameter, with the size parameters it needs before it"""
        rng, p, roll = self.rng, f'p{k}', self.rng.random()
        t = self.scalar()
        if roll < .3: return f'[in] {t} {p}'
        if roll < .4: return f'[out] {t} *{p}'
        if roll < .47: return f'[in, out] {t} *{p}'
        if roll < .53: return f'[in, {rng.choice(["unique", "ref", "ptr"])}] {t} *{p}'
        if roll < .59: return f'[in, string] {rng.choice(["char", "wchar_t", "unsigned char", "byte"])} *{p}'
        if roll < .66: return f'[in] long {p}n, [{rng.choice(["in", "out", "in, out"])}, size_is({p}n)] {t} {p}[]'
        if roll < .71: return f'[in] long {p}n, [out] long *{p}l, [out, size_is({p}n), length_is(*{p}l)] {t} {p}[]'
        if roll < .76: return f'[in] long {p}n, [in, size_is({p}n * 2 + 1)] {t} *{p}'
        if roll < .80: return f'[in] long {p}f, [in] long {p}l, [in, first_is({p}f), last_is({p}l)] {t} {p}[{rng.randint(10, 90)}]'
        if roll < .84: return f'[in] {t} {p}[{rng.randint(1, 30)}]'
        if roll < .88: return f'[in, out] {t} **{p}'
        if roll < .91: return f'[out, string] char **{p}'
        conf = self.conformant
        if roll < .95 and conf: return f'[in] {rng.choice(conf)} *{p}'
        return f'[in] {t} *{p}'

    def method(self, name, ret, handle=None):
        ps = [self.param(k) for k in range(self.rng.randint(0, 5))]
        if handle: ps.insert(0, handle)
        return f'{ret} {name}({", ".join(ps) or "void"});'

def header(rng, extra=()):
    attrs = [f'uuid({guid(rng)})', f'version({rng.randint(0, 9)}.{rng.randint(0, 99)})', *extra]
    if rng.random() < .6: attrs.append(f'pointer_default({rng.choice(["ref", "unique", "ptr"])})')
    return attrs

def rpc(rng, idl, i):
    ctx = rng.random() < .25
    handles = rng.choice(['explicit', 'explicit', 'auto', 'implicit', 'custom'])
    extra = []
    if handles == 'explicit' and rng.random() < .3: extra.append(f'endpoint("ncacn_ip_tcp:[{rng.randint(1000, 9999)}]", "ncacn_np:[\\\\pipe\\\\p{i}]")')
    body = []
    idl.define(rng.randint(1, 8))
    if ctx:
        body.append('typedef [context_handle] void *CTX;')
        body.append('void Open([in] handle_t h, [out] CTX *c);\nvoid Close([in, out] CTX *c);')
    if handles == 'custom':
        idl.text.append('typedef [handle] struct tagBIND { long host; short port; } BIND;')
    body += idl.text
    callback = rng.random() < .15
    for k in range(rng.randint(1, 8)):
        ret = rng.choice(['void', 'long', 'short', 'error_status_t', 'hyper', 'double'] + idl.types[:2])
        handle = {'explicit': '[in] handle_t h', 'custom': '[in] BIND b', 'auto': None, 'implicit': None}[handles]
        if ctx and rng.random() < .4: handle = '[in] CTX c'
        attr = rng.choice(['', '', '', '[idempotent] ', '[maybe] ', '[broadcast] ']) if ret == 'void' else ''
        m = idl.method(f'Op{k}', ret, handle)
        if attr == '[maybe] ' and ('[out' in m or 'out, ' in m): attr = ''
        body.append(attr + m)
    if callback: body.append(f'[callback] long Back([in] long a, [in, string] char *s);')
    piped = rng.random() < .08                                    # needs /Oicf
    if piped:
        body.append(f'typedef pipe {rng.choice(["byte", "char", "long", "short"])} PIPE{i};')
        body.append(f'void Send([in] handle_t h, [in] PIPE{i} a);\n    void Fetch([in] handle_t h, [out] PIPE{i} *a);')
    text = f'[ {", ".join(header(rng, extra))} ]\ninterface {"I" + str(i)}\n{{\n    ' + '\n    '.join(body) + '\n}\n'
    acf = None
    if handles == 'implicit': acf = f'[implicit_handle(handle_t H{i})] interface I{i} {{ }}\n'
    elif handles == 'auto' and rng.random() < .5: acf = f'[auto_handle] interface I{i} {{ }}\n'
    elif rng.random() < .25:
        acf = rng.choice([f'[explicit_handle] interface I{i} {{ }}\n', f'interface I{i} {{ [fault_status, comm_status] Op0(); }}\n',
                          f'[code] interface I{i} {{ [nocode] Op0(); }}\n', f'[nocode] interface I{i} {{ [code] Op0(); }}\n',
                          f'[enable_allocate] interface I{i} {{ }}\n'])
    return text, acf, piped

UNKNOWN = '''[ uuid(00000000-0000-0000-C000-000000000046), object, pointer_default(unique) ]
interface IUnknown
{
    typedef long HRESULT;
    HRESULT QueryInterface([in] long id, [out] long *object);
    unsigned long AddRef();
    unsigned long Release();
}
'''

def objects(rng, idl, i):
    out = []; parent = 'IUnknown'; have = []
    idl.define(rng.randint(0, 5))
    for n in range(rng.randint(1, 4)):
        name = f'IObj{i}x{n}'
        body = idl.text if n == 0 else []
        for k in range(rng.randint(1, 6)):
            roll = rng.random()
            if roll < .1: body.append(f'[local] HRESULT M{n}x{k}([in] long a, [in] void *v);\n    [call_as(M{n}x{k})] HRESULT R{n}x{k}([in] long a);')
            elif roll < .18 and have: body.append(f'HRESULT M{n}x{k}([in] {rng.choice(have)} *other, [out] {rng.choice(have)} **back);')
            elif roll < .24: body.append(f'HRESULT M{n}x{k}([in] long *iid, [out, iid_is(iid)] IUnknown **thing);'.replace('long *iid', 'IID *iid'))
            else: body.append(idl.method(f'M{n}x{k}', 'HRESULT'))
        attrs = [f'uuid({guid(rng)})', 'object']
        if rng.random() < .5: attrs.append(f'pointer_default({rng.choice(["ref", "unique", "ptr"])})')
        if rng.random() < .1: attrs.append('local')
        out.append(f'[ {", ".join(attrs)} ]\ninterface {name} : {parent}\n{{\n    ' + '\n    '.join(body) + '\n}\n')
        have.append(name)
        if rng.random() < .5: parent = name
    text = ''.join(out)
    return text

BROKEN = ['undefined type', 'duplicate', 'missing brace', 'bad attribute', 'no size', 'missing import', 'out by value']

def break_it(rng, text):
    how = rng.choice(BROKEN)
    add = {'undefined type': 'void Bad([in] NoSuchType t);', 'duplicate': 'void Twice(); void Twice();', 'missing brace': 'typedef struct { long a; ;',
           'bad attribute': 'void Bad([sideways] long t);', 'no size': 'void Bad([in] long a[]);', 'out by value': 'void Bad([out] long t);'}.get(how)
    if how == 'missing import': return 'import "nothere.idl";\n' + text
    at = text.rindex('}')
    return text[:at] + '    ' + add + '\n' + text[at:]

def switches(rng, object_, piped):
    o = []
    def one(p, choices):
        if rng.random() < p: o.append(rng.choice(choices))
    if piped: o.append('/Oicf')
    else: one(.55, ['/Os', '/Oi', '/Oic', '/Oicf'])
    one(.3, ['/Zp1', '/Zp2', '/Zp4', '/Zp8', '/pack 2', '/align 4'])
    one(.2, ['/char signed', '/char unsigned', '/char ascii7'])
    one(.2, ['/W0', '/W2', '/W4', '/W3 /WX', '/no_warn'])
    one(.2, ['/error ref', '/error enum', '/error bounds_check', '/error stub_data', '/error allocation', '/error none'])
    one(.12, ['/env win32', '/win32', '/env powermac'] if object_ or piped else ['/env win32', '/win32', '/env win16', '/env dos', '/env mac', '/env powermac'])
    one(.1, ['/ms_ext', '/c_ext', '/ms_union', '/oldnames', '/app_config'])
    one(.02, ['/mktyplib203', '/osf'])                            # both refuse most of what is generated here
    one(.08, ['/rpcss', '/lcid 1033', '/nologo', '/confirm'])
    if rng.random() < .1: o += ['/Oicf', '/hookole'] if not any(x.startswith('/Oi') or x == '/Os' for x in o) else []
    one(.07, ['/Zs', '/syntax_check'])
    if not object_:
        one(.2, ['/client stub', '/client none'])
        one(.2, ['/server stub', '/server none'])
        one(.15, ['/use_epv', '/no_default_epv'])
        one(.15, ['/prefix all z_', '/prefix client c_', '/prefix server s_', '/prefix switch w_', '/prefix client c_ server s_'])
        one(.12, ['/header other.h', '/h two.h', '/cstub cc.c', '/sstub ss.c'])
    else:
        one(.2, ['/header other.h', '/proxy pr.c', '/iid id.c', '/dlldata dd.c'])
    one(.07, ['/o msgs.txt'])
    rng.shuffle(o)
    return o

def main(out, seed, count):
    rng = random.Random(seed)
    for i in range(count):
        d = f'{out}/{i:04d}'; os.makedirs(d)
        def put(name, text):
            with open(f'{d}/{name}', 'w', newline='\r\n') as f: f.write(text)
        object_ = i % 5 in (1, 3)
        stem = f'f{rng.randint(0, 99999)}' if rng.random() < .8 else f'LongInterfaceName{rng.randint(0, 999)}'
        idl = Idl(rng, 'q'); top = ''
        if rng.random() < .3:                                     # types from a second file
            other = Idl(rng, 'z'); other.define(rng.randint(1, 4))
            put('types.idl', f'/* shared */\n' + '\n'.join(other.text) + '\n')
            top = 'import "types.idl";\n'; idl.types += other.types
        acf, piped = None, False
        if object_:
            text = objects(rng, idl, i)
            if 'IID' in text: top += 'typedef struct tagIID { long a; short b; short c; char d[8]; } IID;\n'
            put('unk.idl', UNKNOWN); top = 'import "unk.idl";\n' + top
            if rng.random() < .2: put('dlldata.c', '/* kept */\nEXTERN_PROXY_FILE( earlier )\n\n\nPROXYFILE_LIST_START\n  REFERENCE_PROXY_FILE( earlier ),\nPROXYFILE_LIST_END\n')
        else:
            text, acf, piped = rpc(rng, idl, i)
        text = f'// job {i}\n' + top + text
        if i % 10 == 4: text = break_it(rng, text)
        put(f'{stem}.idl', text)
        args = ['/no_cpp'] + switches(rng, object_, piped)
        if acf:
            put(f'{stem}.acf', acf)
            if rng.random() < .3: args.append(f'/acf {stem}.acf')
            if 'auto_handle' not in acf and 'implicit' not in acf and '/app_config' in args: args.remove('/app_config')
        if rng.random() < .08:                                    # the switches from a response file
            put('resp.rsp', '\n'.join(args[1:]) + '\n'); args = [args[0], '@resp.rsp']
        open(f'{d}/ARGS', 'w').write(' '.join(args) + f' {stem}.idl\n')

if __name__ == '__main__':
    main(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
