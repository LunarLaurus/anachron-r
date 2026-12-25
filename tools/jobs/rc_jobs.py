#!/usr/bin/env python3
"""Seeded resource scripts for RC: string tables, menus, dialogs, accelerators, raw data, version blocks and one missing
file in ten. usage: rc_jobs.py OUT SEED COUNT"""
import os, random, struct, sys
out, seed, n = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); rng = random.Random(seed)
for i in range(n):
    d = f'{out}/{i:04d}'; os.makedirs(d); ids = rng.sample(range(100, 9000), 40)
    rc = '#include <winresrc.h>\n#include "res.h"\n'
    open(f'{d}/res.h', 'w').write(''.join(f'#define ID_{k} {v}\n' for k, v in enumerate(ids)))
    rc += 'STRINGTABLE\nBEGIN\n' + ''.join(f'  ID_{k} "string {rng.randint(0,10**6)} \\t tab\\n"\n' for k in range(rng.randint(1, 20))) + 'END\n'
    rc += f'ID_20 MENU\nBEGIN\n POPUP "&File"\n BEGIN\n  MENUITEM "&Open\\tCtrl+O", ID_21\n  MENUITEM SEPARATOR\n  MENUITEM "E&xit", ID_22{", GRAYED" if i%2 else ""}\n END\nEND\n'
    rc += f'ID_23 DIALOG DISCARDABLE 0, 0, {rng.randint(100,300)}, {rng.randint(50,200)}\nSTYLE DS_MODALFRAME | WS_POPUP | WS_CAPTION\nCAPTION "About {i}"\nFONT 8, "MS Sans Serif"\nBEGIN\n  DEFPUSHBUTTON "OK",IDOK,10,10,50,14\n  LTEXT "Version {rng.randint(1,9)}",ID_24,10,30,100,8\n  EDITTEXT ID_25,10,45,80,12,ES_AUTOHSCROLL\nEND\n'
    rc += 'ID_26 ACCELERATORS\nBEGIN\n "O", ID_21, VIRTKEY, CONTROL\n VK_F1, ID_27, VIRTKEY\nEND\n'
    rc += f'ID_28 RCDATA\nBEGIN\n {rng.randint(0,65535)}, {rng.randint(0,10**9)}L, "raw\\0", 0x{rng.randint(0,65535):x}\nEND\n'
    open(f'{d}/blob.bin', 'wb').write(bytes(rng.getrandbits(8) for _ in range(rng.randint(1, 3000))))
    rc += 'ID_29 BINARY "blob.bin"\n'
    v = [rng.randint(0, 99) for _ in range(4)]
    rc += f'VS_VERSION_INFO VERSIONINFO\n FILEVERSION {",".join(map(str,v))}\n FILEOS 0x40004L\n FILETYPE 0x1L\nBEGIN\n BLOCK "StringFileInfo"\n BEGIN\n  BLOCK "040904b0"\n  BEGIN\n   VALUE "CompanyName", "Example {i}\\0"\n  END\n END\n BLOCK "VarFileInfo"\n BEGIN\n  VALUE "Translation", 0x409, 1200\n END\nEND\n'
    opts = ['', '/d NDEBUG', '/l 0x809', '/x /i C:\\INCLUDE', '/v'][i % 5]
    if i % 10 == 9: rc += 'ID_30 BINARY "missing.bin"\n'
    open(f'{d}/t.rc', 'w').write(rc.replace('\n', '\r\n'))
    open(f'{d}/ARGS', 'w').write(f'{opts} /fo t.res t.rc'.strip())
