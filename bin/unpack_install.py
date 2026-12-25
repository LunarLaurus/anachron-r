#!/usr/bin/env python3
"""Unpack a tree of KWAJ-compressed install-disk files (names ending in '$' or '_').

Usage: unpack_install.py SRC_TREE DEST_TREE KWAJX_BINARY

For each file, runs kwajx and writes DEST/<same relative path> with a guessed
name. Files that are not KWAJ are copied unchanged. Guessed extensions come from
the truncated FAT name (EX$ -> EXE, DL$ -> DLL, ...) and are recorded in
DEST/names.tsv so any guess can be checked.
"""
import os, shutil, subprocess, sys, tempfile

EXT_MAP = {'EX$': 'EXE', 'DL$': 'DLL', 'CO$': 'COM', 'SY$': 'SYS', 'IC$': 'ICO',
           'CP$': 'CPP', 'LI$': 'LIB', 'HL$': 'HLP', 'TX$': 'TXT', 'IN$': 'INI',
           'FN$': 'FNT', 'FO$': 'FON', 'MX$': 'MXX', 'ER$': 'ERR', 'BA$': 'BAT',
           'IC$': 'ICO', 'OV$': 'OVL', 'EX_': 'EXE', 'DL_': 'DLL',
           'OB$': 'OBJ', 'OB_': 'OBJ', 'FD$': 'FD', 'FI$': 'FI', 'H$': 'H', 'H_': 'H'}

def guess_name(fname):
    if '.' not in fname:
        return fname, False
    base, ext = fname.rsplit('.', 1)
    key = ext[:2] + ext[2:3] if len(ext) == 3 else ext
    for k, v in EXT_MAP.items():
        if ext.upper() == k:
            return f"{base}.{v}", True
    if ext.endswith('$') or ext.endswith('_'):
        return f"{base}.{ext[:-1]}", False
    return fname, False

def main(src, dest, kwajx):
    os.makedirs(dest, exist_ok=True)
    log = open(os.path.join(dest, 'names.tsv'), 'w')
    log.write("source\tdest\tguessed\tkind\n")
    counts = {'kwaj': 0, 'copied': 0, 'failed': 0}
    for root, _, files in os.walk(src):
        for f in files:
            sp = os.path.join(root, f)
            rel = os.path.relpath(root, src)
            outdir = os.path.join(dest, rel)
            os.makedirs(outdir, exist_ok=True)
            with open(sp, 'rb') as fh:
                magic = fh.read(4)
            if magic != b'KWAJ':
                shutil.copy(sp, os.path.join(outdir, f))
                counts['copied'] += 1
                log.write(f"{sp}\t{os.path.join(outdir, f)}\tunchanged\tplain\n")
                continue
            tmp = tempfile.mkdtemp(prefix='kwaj-')
            r = subprocess.run([kwajx, sp, tmp], capture_output=True, text=True)
            produced = os.listdir(tmp)
            if r.returncode != 0 or not produced:
                counts['failed'] += 1
                log.write(f"{sp}\t-\tFAILED\t{r.stderr.strip()}\n")
                shutil.rmtree(tmp, ignore_errors=True)
                continue
            hdr = produced[0]
            newname, sure = guess_name(f)
            if hdr.upper() == newname.upper() or '.' in hdr:
                finalname = hdr
            else:
                # header gave a bare base name (e.g. LINK); attach the guessed extension
                ext = newname.rsplit('.', 1)[1] if '.' in newname else ''
                finalname = f"{hdr}.{ext}" if ext else hdr
            shutil.move(os.path.join(tmp, hdr), os.path.join(outdir, finalname))
            shutil.rmtree(tmp, ignore_errors=True)
            counts['kwaj'] += 1
            log.write(f"{sp}\t{os.path.join(outdir, finalname)}\t{finalname}\t{'known-ext' if sure else 'guess'}\n")
    log.close()
    print(counts)

if __name__ == '__main__':
    main(*sys.argv[1:4])
