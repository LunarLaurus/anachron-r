#!/usr/bin/env python3
"""Download the retail MS C/C++ 7.0 floppy set, check its hash and unpack it into ./toolset (Windows or Linux).

usage: fetch_toolset.py [already-downloaded.zip]
The floppy images are read here; the KWAJ-compressed files are expanded by kwajx (a bundled prebuilt one, or
built from bin/kwajx.c and the libmspack submodule (third_party/libmspack) with gcc).
"""
import hashlib, io, os, shutil, struct, subprocess, sys, urllib.request, zipfile

URL = 'https://archive.org/download/microsoft-c-cpp-7.0-3-20-1992-3.5-1.44mb.-7z/Microsoft%20CC%2B%2B%207.0.zip'
SHA1 = 'be09b0d4c594607205d29d76588c16f44e76590b'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, '.deps', 'msc7')

def fat12(image, out):
    """Extract every file of a FAT12 floppy image."""
    bps, spc, reserved, nfat, nroot = struct.unpack_from('<HBHBH', image, 11)
    spf = struct.unpack_from('<H', image, 22)[0]
    fat = image[reserved*bps:(reserved+spf)*bps]
    root = (reserved + nfat*spf) * bps
    data = root + (nroot*32 + bps - 1)//bps*bps
    def chain(c):
        buf = b''
        for _ in range(4096):
            if not 2 <= c < 0xff0: break
            buf += image[data + (c-2)*spc*bps : data + (c-1)*spc*bps]
            v = struct.unpack_from('<H', fat, c*3//2)[0]; c = v >> 4 if c & 1 else v & 0xfff
        return buf
    def walk(entries, path):
        os.makedirs(path, exist_ok=True)
        for p in range(0, len(entries), 32):
            e = entries[p:p+32]
            if not e or e[0] == 0: break
            if e[0] in (0xe5, 0x2e) or e[11] & 0x08: continue
            name = e[:8].decode('cp437').rstrip(); ext = e[8:11].decode('cp437').rstrip()
            name += '.' + ext if ext else ''
            if '/' in name or '\\' in name: continue
            start, size = struct.unpack_from('<H', e, 26)[0], struct.unpack_from('<I', e, 28)[0]
            if e[11] & 0x10: walk(chain(start), os.path.join(path, name))
            else: open(os.path.join(path, name), 'wb').write(chain(start)[:size])
    walk(image[root:root+nroot*32], out)

def kwajx():
    exe = '.exe' if os.name == 'nt' else ''
    for p in (os.path.join(ROOT, 'prebuilt', 'windows-x64' if exe else 'linux-x64', 'kwajx' + exe), os.path.join(D, 'kwajx' + exe)):
        if os.path.exists(p): return p
    src = os.path.join(ROOT, 'third_party', 'libmspack', 'libmspack', 'mspack')   # git submodule; git submodule update --init
    subprocess.run(['gcc', '-O2', '-w', '-I', src, '-o', p, os.path.join(ROOT, 'bin', 'kwajx.c')]
                   + [os.path.join(src, f) for f in ('system.c', 'kwajd.c', 'lzssd.c', 'mszipd.c')], check=True)
    return p

def main():
    os.makedirs(D, exist_ok=True)
    zp = sys.argv[1] if len(sys.argv) > 1 else os.path.join(D, 'c7.zip')
    if not os.path.exists(zp): print('downloading', URL); urllib.request.urlretrieve(URL, zp)
    got = hashlib.sha1(open(zp, 'rb').read()).hexdigest()
    if got != SHA1: sys.exit(f'hash mismatch: {got}, expected {SHA1}')
    disks, un = os.path.join(D, 'disks'), os.path.join(D, 'un')
    for x in (disks, un): shutil.rmtree(x, ignore_errors=True)
    with zipfile.ZipFile(zp) as z:
        for n in z.namelist():
            stem = os.path.splitext(os.path.basename(n))[0].upper()
            if stem: fat12(z.read(n), os.path.join(disks, stem))
    tool = kwajx()
    sys.path.insert(0, os.path.join(ROOT, 'bin'))
    import unpack_install
    unpack_install.main(disks, un, tool)
    out = os.path.join(ROOT, 'toolset')
    for cur, _, files in os.walk(un):
        parts = os.path.relpath(cur, un).split(os.sep)
        up = [p.upper() for p in parts]
        for f in files:
            src, ext = os.path.join(cur, f), f.rsplit('.', 1)[-1].upper()
            if 'INCLUDE' in up:
                name = f[:-4] + '.INL' if ext == 'INI' else f          # AFX.IN$ is an .inl header, not an .ini
                dst = os.path.join(out, 'INCLUDE', *parts[up.index('INCLUDE')+1:], name)
            elif 'LIB' in up and ext == 'LIB': dst = os.path.join(out, 'LIB', f)
            elif 'BIN' in up and ext in ('EXE', 'ERR', 'DLL'): dst = os.path.join(out, 'BIN', f)
            else: continue
            os.makedirs(os.path.dirname(dst), exist_ok=True); shutil.copy(src, dst)
    if not os.environ.get('NO_HX'):                   # HDPMI32.EXE is only needed to run the originals under DOSBox
        import fetch_hx
        fetch_hx.install(os.path.join(out, 'BIN'))
    print('toolset ready:', out, '\nsample and MFC sources are under', un)

if __name__ == '__main__': main()
