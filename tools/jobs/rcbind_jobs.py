#!/usr/bin/env python3
"""Jobs that bind resources into a 16-bit Windows program with RC: seeded resource scripts (icons, cursors, bitmaps,
menus, dialogs, strings, accelerators, raw and named data) and seeded NE programs and libraries to put them in.

usage: rcbind_jobs.py OUT CC TOOLSET --linker "COMMAND" [--linker ...] [--rc RC RCINSTALL] [--seed S] [--count N]
CC and TOOLSET compile the program's objects (this toolkit's msc7-r and its toolset). Each COMMAND links them: a command
line such as this toolkit's LINK 5.30, or "wine /path/LINK.EXE". The programs take turns between the linkers. No C library
is used, so nothing but the linker is needed. With --rc (this toolkit's RC 3.11 and its install, whose /r is compared on
its own) some jobs bind a ready .res file."""
import argparse, os, random, shlex, shutil, struct, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import wineprefix

a = argparse.ArgumentParser()
a.add_argument('out'); a.add_argument('cc'); a.add_argument('toolset'); a.add_argument('--linker', action='append', required=True)
a.add_argument('--rc', nargs=2); a.add_argument('--seed', type=int, default=1); a.add_argument('--count', type=int, default=40)
o = a.parse_args()
WORDS = ['File', 'Edit', 'View', 'Help', 'Open', 'Save', 'Quit', 'About the program', 'x', 'A longer caption with spaces']

def words(rng): return '"' + rng.choice(WORDS) + '"'

def icon(rng, cursor):
    """a .ICO or .CUR file: one or two images of a 1 or 4 bit DIB with its mask"""
    images = []
    for size in rng.sample([16, 32], rng.choice([1, 1, 2])):
        bits = 1 if cursor else rng.choice([1, 4])
        head = struct.pack('<IiiHHIIiiII', 40, size, size * 2, 1, bits, 0, 0, 0, 0, 0, 0)
        palette = bytes(4) + b'\xff\xff\xff\x00' + bytes(rng.getrandbits(8) if i % 4 != 3 else 0 for i in range(((1 << bits) - 2) * 4))
        pixels = bytes(rng.getrandbits(8) for _ in range((size * bits + 31) // 32 * 4 * size))
        mask = bytes(rng.getrandbits(8) for _ in range((size + 31) // 32 * 4 * size))
        images.append((size, bits, head + palette + pixels + mask))
    out = struct.pack('<HHH', 0, 2 if cursor else 1, len(images)); at = 6 + 16 * len(images)
    for size, bits, data in images:
        x, y = (rng.randrange(size), rng.randrange(size)) if cursor else (1, bits)
        out += struct.pack('<BBBBHHII', size, size, 0 if bits == 8 else 1 << bits, 0, x, y, len(data), at); at += len(data)
    return out + b''.join(d for _, _, d in images)

def bitmap(rng):
    w, h, bits = rng.randint(1, 48), rng.randint(1, 48), rng.choice([1, 4, 8])
    palette = bytes(rng.getrandbits(8) if i % 4 != 3 else 0 for i in range((1 << bits) * 4))
    pixels = bytes(rng.getrandbits(8) for _ in range((w * bits + 31) // 32 * 4 * h))
    off = 14 + 40 + len(palette)
    return struct.pack('<2sIHHI', b'BM', off + len(pixels), 0, 0, off) + struct.pack('<IiiHHIIiiII', 40, w, h, 1, bits, 0, len(pixels), 0, 0, 0, 0) + palette + pixels

def script(rng, d):
    out = []
    flags = lambda: rng.choice(['', '', 'PRELOAD ', 'LOADONCALL ', 'FIXED ', 'MOVEABLE ', 'DISCARDABLE ', 'PRELOAD FIXED ', 'LOADONCALL MOVEABLE DISCARDABLE ', 'IMPURE '])
    kinds = ['rcdata', 'strings', 'menu', 'dialog', 'accel', 'named', 'custom', 'icon', 'cursor', 'bitmap', 'file']
    for k in range(rng.randint(1, 9)):
        ident = 100 + 20 * k; name = str(ident) if rng.random() < 0.8 else f'RES{ident}'
        what = rng.choice(kinds)
        if what == 'rcdata': out += [f'{name} RCDATA {flags()}', 'BEGIN', '  ' + ', '.join(str(rng.randint(0, 65535)) for _ in range(rng.randint(1, 40))) + ', ' + words(rng), 'END']
        elif what == 'strings': out += [f'STRINGTABLE {flags()}', 'BEGIN'] + [f'  {ident + i}, {words(rng)}' for i in range(rng.randint(1, 18))] + ['END']
        elif what == 'menu': out += [f'{name} MENU {flags()}', 'BEGIN', f'  POPUP {words(rng)}', '  BEGIN'] + [f'    MENUITEM {words(rng)}, {ident + i}' for i in range(rng.randint(1, 5))] + ['    MENUITEM SEPARATOR', '  END', 'END']
        elif what == 'dialog': out += [f'{name} DIALOG {flags()}{rng.randint(0, 50)}, {rng.randint(0, 50)}, {rng.randint(50, 200)}, {rng.randint(30, 120)}', 'STYLE 0x80C00000L', f'CAPTION {words(rng)}', 'BEGIN', f'  LTEXT {words(rng)}, {ident + 1}, 4, 4, 80, 9', f'  PUSHBUTTON {words(rng)}, 1, 4, 20, 40, 14', 'END']
        elif what == 'accel': out += [f'{name} ACCELERATORS', 'BEGIN', f'  "^{rng.choice("abcxyz")}", {ident + 1}', f'  {rng.randint(112, 123)}, {ident + 2}, VIRTKEY', 'END']
        elif what == 'named': out += [f'N{ident} RCDATA {flags()}', 'BEGIN', f'  {words(rng)}', 'END']
        elif what == 'custom': out += [f'{name} MYTYPE {flags()}', 'BEGIN', f'  {words(rng)}', 'END']
        elif what == 'icon': open(f'{d}/i{k}.ico', 'wb').write(icon(rng, False)); out.append(f'{name} ICON {flags()}i{k}.ico')
        elif what == 'cursor': open(f'{d}/c{k}.cur', 'wb').write(icon(rng, True)); out.append(f'{name} CURSOR {flags()}c{k}.cur')
        elif what == 'bitmap': open(f'{d}/b{k}.bmp', 'wb').write(bitmap(rng)); out.append(f'{name} BITMAP {flags()}b{k}.bmp')
        else:
            open(f'{d}/f{k}.bin', 'wb').write(bytes(rng.getrandbits(8) for _ in range(rng.choice([1, 15, 16, 17, 500, 4000, 40000, 70000]))))
            out.append(f'{name} MYFILE {flags()}f{k}.bin')
    open(f'{d}/t.rc', 'w', newline='\r\n').write('\n'.join(out) + '\n')

# ---------------------------------------------------------------- programs
def run(cmd, cwd, env=None):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, stdin=subprocess.DEVNULL, timeout=600)

def set_start(path):
    """give the object a start address (its first segment, offset 0) by rewriting the MODEND record"""
    with open(path, 'rb') as f: data = f.read()
    at = 0
    while data[at] not in (0x8a, 0x8b): at += 3 + struct.unpack_from('<H', data, at + 1)[0]
    body = bytes([0xc1, 0x00, 1, 1, 0, 0])
    record = struct.pack('<BH', 0x8a, len(body) + 1) + body
    with open(path, 'wb') as f: f.write(data[:at] + record + bytes([-sum(record) & 255]))

def program(rng, d, linker):
    """t.exe in folder d: one to three code segments, initialised data, sometimes a library"""
    dll = rng.random() < 0.25
    n = rng.randint(1, 3); objs = []
    for k in range(n):
        table = ','.join(str(rng.randrange(256)) for _ in range(rng.randint(1, 40)))
        body = f'static unsigned char table{k}[{rng.choice([300, 2000, 20000])}]={{{table}}};\n'
        body += ''.join(f'int __far __pascal f{k}_{j}(int a) {{ return a * {rng.randint(2, 99)} + table{k}[a & 255]; }}\n' for j in range(rng.randint(1, 12)))
        if k == 0:
            body = 'int _acrtused = 1;\n' + body                  # the linker asks for __acrtused: no C library here
            body += 'int __far __pascal WinMain(int a, int b, char __far *c, int e) { return f0_0(a + b + e + c[0]); }\n'
        open(f'{d}/M{k}.C', 'w', newline='\r\n').write(body)
        flags = ['/c', '/AM', '/Gw', '/Gs', rng.choice(['/Od', '/Ox']), '/NT', f'SEG{k}_TEXT']
        r = run([o.cc, *flags, f'M{k}.C'], d, dict(os.environ, TOOLSET=o.toolset))
        if not os.path.exists(f'{d}/M{k}.OBJ'): sys.exit(f'cannot compile: {r.stdout[-400:]!r}')
        if k == 0: set_start(f'{d}/M0.OBJ')
        objs.append(f'M{k}')
    attrs = lambda: rng.choice(['PRELOAD', 'LOADONCALL']) + ' ' + rng.choice(['MOVEABLE', 'FIXED', 'MOVEABLE DISCARDABLE'])
    text = [f'{"LIBRARY" if dll else "NAME"} TEST{rng.randrange(100)}', f'EXETYPE WINDOWS {rng.choice(["3.0", "3.1"])}']
    if rng.random() < 0.5: text.append("DESCRIPTION 'seeded program'")
    if rng.random() < 0.3: text.append('PROTMODE')
    text += [f'CODE {attrs()}', f'DATA PRELOAD MOVEABLE {"SINGLE" if dll else "MULTIPLE"}', f'HEAPSIZE {rng.choice([0, 1024, 4096])}']
    if not dll: text.append(f'STACKSIZE {rng.choice([5120, 8192])}')
    text += ['SEGMENTS'] + [f' SEG{k}_TEXT {attrs()}' for k in range(n)]
    text += ['EXPORTS'] + [f' f{k}_0 @{k + 1}' for k in range(n)]
    open(f'{d}/t.def', 'w', newline='\r\n').write('\n'.join(text) + '\n')
    align = rng.choice(['', ' /AL:16', ' /AL:32', ' /AL:512'])
    open(f'{d}/t.lnk', 'w', newline='\r\n').write(f'{"+".join(objs)} /NOD /NOE{align}\nt.exe\nnul\n\nt.def;\n')
    env = dict(os.environ, TOOLSET=o.toolset)
    if linker[0] == 'wine': env = wine_env
    r = run([*linker, '@t.lnk'], d, env)
    made = [f for f in os.listdir(d) if f.lower() == 't.exe']
    if not made: sys.exit(f'cannot link: exit {r.returncode} {r.stdout[-600:]!r}')
    return made[0], dll

# ---------------------------------------------------------------- jobs
def switches(rng):
    pick = ['-30', '-31', '-k', '-p', '-t', '-m', '-l', '-e', '-v', '-z']
    return ' '.join(rng.sample(pick, rng.choice([0, 0, 1, 1, 2, 3])))

linkers = [shlex.split(x) for x in o.linker]
wine_env, scratch = {}, None
if any(x[0] == 'wine' for x in linkers):                  # a prefix of its own (tools/wineprefix.py)
    scratch = tempfile.mkdtemp(); wine_env = {'HOME': os.environ.get('HOME', '/root'), 'PATH': '/usr/bin:/bin', 'WINEPREFIX': scratch + '/prefix', 'WINEDEBUG': '-all', 'LIB': 'C:\\LIB'}
    wineprefix.clone(wine_env['WINEPREFIX'])
o.cc, o.toolset = os.path.abspath(o.cc), os.path.abspath(o.toolset)
for i in range(o.count):
    rng = random.Random(o.seed * 7919 + i)
    d = os.path.abspath(f'{o.out}/{i:04d}'); os.makedirs(d)
    script(rng, d)
    w = tempfile.mkdtemp()
    exe, dll = program(rng, w, linkers[i % len(linkers)])
    name = 't.dll' if dll and rng.random() < 0.5 else 't.exe'
    shutil.copy(f'{w}/{exe}', f'{d}/{name}')
    shutil.rmtree(w)
    form = rng.choice(['rc', 'rc', 'rc', 'rc', 'res', 'res', 'res', 'fe', 'missing', 'notne'])
    s = switches(rng)
    if form == 'res' and o.rc:
        run([os.path.abspath(o.rc[0]), '-r t.rc'], d, dict(os.environ, TOOLSET=os.path.abspath(o.rc[1])))
        made = [f for f in os.listdir(d) if f.lower() == 't.res']
    else: made = []
    if made:
        os.rename(f'{d}/{made[0]}', f'{d}/t.res'); args = f'{s} t.res {name}'
    elif form == 'fe': args = f'{s} -fe out.exe t.rc {name}'
    elif form == 'missing': args = f'{s} t.rc nosuch.exe'
    else: args = f'{s} t.rc {name}'
    if form == 'notne':                                   # a plain DOS program: RC must refuse it
        open(f'{d}/{name}', 'wb').write(b'MZ' + struct.pack('<13H', 64, 1, 0, 2, 0, 65535, 0, 256, 0, 0, 0, 28, 0) + bytes(36))
    open(f'{d}/ARGS', 'w').write(' '.join(args.split()))
if scratch:
    subprocess.run(['wineserver', '-k'], env=dict(os.environ, **wine_env), capture_output=True); shutil.rmtree(scratch)
print(f'{o.count} jobs in {o.out}')
