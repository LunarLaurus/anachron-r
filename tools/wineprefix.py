"""New Wine prefixes made from one template, so that wineboot runs once per Wine version and not once per run.

clone(path) makes a prefix at path. The template lives in ~/.cache/anachron-wineprefix (WINE_TEMPLATES moves it). Wine's
own DLLs and programs are hard links to the template's, so a clone takes little time and disk; registry, settings and
users' folders are copies, and everything a run adds stays in the clone. A clone that writes into a linked file in place
changes the template too: the sizes and dates of the linked files are checked before every clone, and the template is
made again when one differs. A file lock makes parallel runs safe. WINE_FRESH=1 runs wineboot in path itself, as before.

usage: wineprefix.py DIR      (makes one clone, for timing and for scripts)"""
import contextlib, hashlib, json, os, shutil, subprocess, sys, tempfile

LINKED = ('.dll', '.exe', '.drv', '.sys', '.cpl', '.ocx', '.ax', '.acm', '.tlb', '.nls', '.ttf', '.fon', '.ds', '.mui', '.com', '.msc')

def root(): return os.environ.get('WINE_TEMPLATES') or os.path.expanduser('~/.cache/anachron-wineprefix')

def env_for(prefix):
    """nothing of the caller's or of a tool's spec, so that the template is the same whoever makes it"""
    return {'HOME': os.environ.get('HOME', '/root'), 'PATH': '/usr/bin:/bin', 'WINEPREFIX': prefix, 'WINEDEBUG': '-all'}

def boot(prefix):
    env = env_for(prefix)
    subprocess.run(['wineboot', '-i'], env=env, capture_output=True, check=True)
    subprocess.run(['wineserver', '-w'], env=env)

def serve(env):
    """A wineserver that stays for the runs to come, with Wine's background services already started. They keep the
    handles of whatever started them: started by a run whose output is captured, they hold that run's pipe open, and it
    takes a minute to return. So they are started here, with nothing to hold."""
    quiet = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run(['wineserver', '-p60'], env=env, **quiet)
    subprocess.run(['wine', 'cmd', '/c', 'exit'], env=env, **quiet)

def key():
    """a new Wine, another HOME (the prefix links to folders in it) or another user needs a new template"""
    wine = os.path.realpath(shutil.which('wine'))
    st = os.stat(wine)
    version = subprocess.run(['wine', '--version'], capture_output=True, env=env_for('/nonexistent')).stdout
    return hashlib.sha256(repr((wine, st.st_size, st.st_mtime_ns, version, os.environ.get('HOME'), os.getuid())).encode()).hexdigest()[:16]

def linked(rel):
    """whether a file of the prefix (a path relative to it) is shared with the clones"""
    return rel.startswith('drive_c' + os.sep) and not rel.startswith(os.path.join('drive_c', 'users') + os.sep) and rel.lower().endswith(LINKED)

def walk(prefix):
    """(relative path, is a link, is a folder) for everything in a prefix but the server's own lock"""
    for base, dirs, files in os.walk(prefix):
        dirs.sort()
        for name in dirs + sorted(files):
            path = os.path.join(base, name); rel = os.path.relpath(path, prefix)
            if rel == 'wineserver': continue
            link = os.path.islink(path)
            yield rel, link, not link and name in dirs

def stamp(prefix):
    out = {}
    for rel, link, folder in walk(prefix):
        if link or folder or not linked(rel): continue
        st = os.stat(os.path.join(prefix, rel)); out[rel] = [st.st_size, st.st_mtime_ns]
    return out

def intact(template, record):
    try:
        with open(record) as f: want = json.load(f)
        return os.path.isdir(template) and stamp(template) == want
    except (OSError, ValueError): return False

def copy_tree(template, dst):
    os.makedirs(dst, exist_ok=True)
    for rel, link, folder in walk(template):
        src, out = os.path.join(template, rel), os.path.join(dst, rel)
        if link: os.symlink(os.readlink(src), out)
        elif folder: os.makedirs(out, exist_ok=True)
        elif linked(rel):
            try: os.link(src, out)
            except OSError: shutil.copy2(src, out)          # another file system: a plain copy
        elif os.path.isfile(src): shutil.copy2(src, out)

@contextlib.contextmanager
def locked(path):
    with open(path, 'w') as f:
        try: import fcntl                                    # POSIX only
        except ImportError:                                  # a Windows host: lock the first byte, released on close
            import msvcrt
            msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)
        else: fcntl.flock(f, fcntl.LOCK_EX)
        yield

def clone(dst, make=boot):
    """a prefix at dst; one that is already there is left as it is. make(path) builds a template (tests replace it)"""
    if os.path.exists(os.path.join(dst, 'system.reg')): return
    if os.environ.get('WINE_FRESH'): make(dst); return
    k = key(); base = root(); os.makedirs(base, exist_ok=True)
    template, record = f'{base}/{k}', f'{base}/{k}.json'
    with locked(f'{base}/{k}.lock'):
        if not intact(template, record):
            shutil.rmtree(template, ignore_errors=True)
            new = tempfile.mkdtemp(prefix='new-', dir=base)
            try:
                make(new)
                with open(record, 'w') as f: json.dump(stamp(new), f)
                os.rename(new, template)
            finally: shutil.rmtree(new, ignore_errors=True)
        copy_tree(template, dst)

if __name__ == '__main__':
    if len(sys.argv) != 2: sys.exit(__doc__)
    clone(os.path.abspath(sys.argv[1]))
