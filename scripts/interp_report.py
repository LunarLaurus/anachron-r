#!/usr/bin/env python3
"""What still runs in the interpreter, by instruction, for each tool.

usage: interp_report.py [NAME...] [--config FILE] [--work DIR]... [--out FILE]
       interp_report.py TOOL.EXE profile.addr...

The first form reads what has been recorded for each tool in tools/ (the db folder under --work, RECOMP_WORK or
.deps/tools; nothing there is changed; several --work are read together). The program's own files are found through --config (the file of tools/check.py)
or else through the last linux-x64 build. With no NAME, every tool that has a record. --out writes the report to FILE.
The second form reads one program and the profiles given (MSC7_PROFILE=dir writes them).

What is counted is addresses, not how often they ran: each recorded instruction is one. The next build compiles those
the lifter knows; the rest stay interpreted and are listed by mnemonic."""
import argparse, collections, glob, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'recomp'))
import emit16
from earlype import load
from gen32 import lift, No
from capstone import Cs, CS_ARCH_X86, CS_MODE_32

def pe_fallbacks(exe, addresses, at=None):
    """(number the lifter knows, Counter of the mnemonics it does not) for addresses of a 32-bit program loaded at `at`"""
    _, _, base, _, img = load(exe, at)
    md = Cs(CS_ARCH_X86, CS_MODE_32); md.detail = True
    can, cannot = 0, collections.Counter()
    for a in addresses:
        i = next(md.disasm(bytes(img[a - base:a - base + 16]), a, 1), None) if 0 <= a - base < len(img) else None
        if i is None: cannot['(not in the program)'] += 1; continue
        try: lift(i); can += 1
        except Exception: cannot[i.mnemonic] += 1           # No, or an operand the lifter does not expect
    return can, cannot

def dos_fallbacks(dbs):
    """the same for 16-bit databases of one program, which hold the instructions' bytes themselves"""
    can, cannot = 0, collections.Counter()
    seen = {}
    for db in dbs: seen.update(emit16.load(db))
    for i in seen.values():
        if i is None: cannot['(cannot decode)'] += 1; continue
        try: emit16.body(i); can += 1
        except Exception: cannot[i.mnemonic] += 1
    return can, cannot

def addresses(paths):
    out = set()
    for p in paths:
        with open(p) as f: out |= {int(x, 16) for x in f.read().split()}
    return sorted(out)

def install_of(spec, work, config):
    """the folder the tool's programs are in, or None"""
    entry = (config or {}).get('tools', {}).get(spec['name'], {})
    if 'install' in entry: return os.path.join(ROOT, entry['install'])
    try:
        with open(f'{work}/{spec["name"]}/build/linux-x64/install') as f: exe = f.read().rsplit(' ', 1)[0]
    except OSError: return None
    end = '/' + spec['exe']
    return exe[:-len(end)] if exe.endswith(end) else None

def tool_report(spec, works, config=None):
    """[(program, recorded, compiled by the next build, Counter of the rest, or None and why)] for a tool"""
    works = [works] if isinstance(works, str) else works
    ext = 'db' if spec['kind'] == 'dos16' else 'addr'
    files = collections.defaultdict(list)                   # program: its records
    for work in works:
        for f in sorted(glob.glob(f'{work}/{spec["name"]}/db/*.{ext}')):
            if os.path.getsize(f): files[os.path.basename(f)[:-len(ext) - 1]].append(f)
    install = next((x for x in (install_of(spec, w, config) for w in works) if x), None)
    modules = {os.path.splitext(os.path.basename(f))[0].upper(): (f, int(base, 16))
               for f, base in spec.get('modules', []) + spec.get('optional_modules', [])}
    rows = []
    for program, paths in sorted(files.items()):
        if ext == 'db':
            can, cannot = dos_fallbacks(paths)
        else:
            file, base = modules.get(program.upper(), (spec['exe'], None))
            if not install or not os.path.exists(os.path.join(install, file)):
                rows.append((program, len(addresses(paths)), None, 'no copy of the program here')); continue
            try: can, cannot = pe_fallbacks(os.path.join(install, file), addresses(paths), base)
            except (ValueError, AssertionError) as e:
                rows.append((program, len(addresses(paths)), None, f'cannot load the program: {e}')); continue
        rows.append((program, can + sum(cannot.values()), can, cannot))
    return rows

def render(reports):
    """reports: {tool: rows of tool_report}, as markdown"""
    out = ['# Instructions that fall back to the interpreter', '',
           'Counts are recorded addresses, not executions. The next build compiles the ones the lifter knows. On a DOS tool `int`',
           'is a call for a DOS or BIOS service, which the host answers from the interpreter: it is there by design.', '',
           '| Tool | Program | Recorded | Compiled by the next build | Stay interpreted | Which |', '|---|---|---|---|---|---|']
    total, none = collections.Counter(), []
    for tool, rows in sorted(reports.items()):
        if not rows: none.append(tool); continue
        for program, recorded, can, cannot in rows:
            if can is None: out.append(f'| `{tool}` | {program} | {recorded} | ? | ? | {cannot} |'); continue
            total.update(cannot)
            which = ', '.join(f'{m} {n}' for m, n in sorted(cannot.items(), key=lambda x: (-x[1], x[0]))) or '-'
            out.append(f'| `{tool}` | {program} | {recorded} | {can} | {sum(cannot.values())} | {which} |')
    if total:
        out += ['', 'All tools together: ' + ', '.join(f'{m} {n}' for m, n in sorted(total.items(), key=lambda x: (-x[1], x[0]))) + '.']
    if none:
        out += ['', 'Nothing recorded (nothing fell back, or no run has recorded yet): ' + ', '.join(f'`{t}`' for t in none) + '.']
    return '\n'.join(out) + '\n'

def main():
    if len(sys.argv) > 2 and sys.argv[1].lower().endswith('.exe') and os.path.isfile(sys.argv[1]):
        addrs = addresses(sys.argv[2:])
        can, cannot = pe_fallbacks(sys.argv[1], addrs)
        print(f'{len(addrs)} addresses were recorded from the interpreter: {can} are compiled ahead of time by the next build, '
              f'{sum(cannot.values())} stay interpreted')
        if cannot: print('  not liftable:', ', '.join(f'{m} x{n}' for m, n in cannot.most_common()))
        return
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument('names', nargs='*'); a.add_argument('--config'); a.add_argument('--out')
    a.add_argument('--work', action='append')
    o = a.parse_args()
    works = o.work or [os.environ.get('RECOMP_WORK', ROOT + '/.deps/tools')]
    config = None
    if o.config:
        with open(o.config) as f: config = json.load(f)
    specs = {}
    for path in glob.glob(ROOT + '/tools/*.json'):
        with open(path) as f: spec = json.load(f)
        specs[spec['name']] = spec
    unknown = [n for n in o.names if n not in specs]
    if unknown: sys.exit('interp_report: no spec for ' + ', '.join(unknown))
    names = o.names or sorted(n for n in specs if any(os.path.isdir(f'{w}/{n}/db') for w in works))
    if not names: sys.exit('interp_report: nothing recorded under ' + ', '.join(works))
    text = render({n: tool_report(specs[n], works, config) for n in names})
    if o.out:
        with open(o.out, 'w') as f: f.write('<!-- Generated by scripts/interp_report.py --out. -->\n' + text)
    else: sys.stdout.write(text)

if __name__ == '__main__': main()
