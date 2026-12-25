#!/usr/bin/env python3
"""Download the HX DOS extender runtime and install its DPMI host, HDPMI32.EXE.

usage: fetch_hx.py [DEST_DIR] [--zip HXRT218.zip]

The runtime is downloaded from the publisher's GitHub release, and two hashes are checked before anything is used: the
SHA-256 of the zip, then the SHA-256 of BIN/HDPMI32.EXE inside it. Nothing is run. Only two members are read out of the
zip, in memory, and written under fixed names: DEST_DIR/HDPMI32.EXE and, when the zip has one, DEST_DIR/HXRT.TXT.
DEST_DIR defaults to .deps/hx. With --zip the download is skipped and the given file is checked the same way.

HX is freeware that may be freely distributed (see prebuilt/dos/HXRT.TXT and the NOTICE file); it is not stored in this
repository.
"""
import hashlib, os, sys, urllib.request, zipfile

VERSION = '2.18'
URL = 'https://github.com/Baron-von-Riedesel/HX/releases/download/v2.18/HXRT218.zip'
ZIP_SIZE = 333065
ZIP_SHA256 = '60971cb6f4e56c61dedc021dbc38a98daa9ba13bd8fb558d3eec087ab47a2448'
MEMBER = 'BIN/HDPMI32.EXE'
EXE_SHA256 = 'dea16b1239addd5bdb7f66688e55f324e0792ebd6009bb9211599d474317a21e'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def install(dest, zip_path=None):
    """Check the HX zip and write HDPMI32.EXE (and HXRT.TXT if present) into dest. Returns the path of HDPMI32.EXE.

    Raises SystemExit with a message when a size or hash differs. Nothing is written before both hashes match.
    """
    cache = os.path.join(ROOT, '.deps', 'hx')
    if zip_path is None:
        zip_path = os.path.join(cache, 'HXRT218.zip')
        if not os.path.exists(zip_path):
            os.makedirs(cache, exist_ok=True)
            print('downloading', URL)
            urllib.request.urlretrieve(URL, zip_path)
    with open(zip_path, 'rb') as f:
        blob = f.read()
    if len(blob) != ZIP_SIZE or sha256(blob) != ZIP_SHA256:
        sys.exit(f'{zip_path}: size {len(blob)} / sha256 {sha256(blob)} differ from the pinned HX {VERSION} release '
                 f'({ZIP_SIZE} bytes, {ZIP_SHA256}); delete it and retry')
    with zipfile.ZipFile(zip_path) as z:
        names = {n.upper(): n for n in z.namelist()}
        if MEMBER.upper() not in names:
            sys.exit(f'{zip_path}: no {MEMBER}')
        exe = z.read(names[MEMBER.upper()])
        if sha256(exe) != EXE_SHA256:
            sys.exit(f'{MEMBER} in {zip_path}: sha256 {sha256(exe)} differs from the pinned {EXE_SHA256}')
        notice = next((z.read(n) for u, n in sorted(names.items()) if u.rsplit('/', 1)[-1] == 'HXRT.TXT'), None)
    os.makedirs(dest, exist_ok=True)
    out = os.path.join(dest, 'HDPMI32.EXE')
    with open(out, 'wb') as f:
        f.write(exe)
    if notice is not None:
        with open(os.path.join(dest, 'HXRT.TXT'), 'wb') as f:
            f.write(notice)
    return out


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    zip_path = argv[argv.index('--zip') + 1] if '--zip' in argv else None
    if zip_path is not None:
        args = [a for a in args if a != zip_path]
    dest = args[0] if args else os.path.join(ROOT, '.deps', 'hx')
    print('installed', install(dest, zip_path))


if __name__ == '__main__':
    main(sys.argv[1:])
