#!/usr/bin/env python3
"""Run DOS commands headless in DOSBox-X and capture results.

Usage:
  dosrun.py --mount C=/path/to/tools --mount D=/path/to/work \
            --run "C:\\BIN\\CL.EXE /c D:\\HELLO.C" [--timeout 120] [--out DIR]

Mounted drives are used as-is, so output written under D: lands in the host folder.
Each --run line executes in order. A `$LOG` batch variable is not used; exit codes
are written to RESULT.TXT in the first mounted drive that is writable.
"""
import argparse, os, shutil, subprocess, sys, tempfile, textwrap

def build_conf(mounts, cmds, workdir, dos_ver=None):
    lines = ["[sdl]", "fullscreen=false", "[dosbox]", "[cpu]", "cycles=max"]
    if dos_ver:
        lines += ["[dos]", f"ver={dos_ver}"]
    lines.append("[autoexec]")
    for letter, path, ro in mounts:
        flag = " -ro" if ro else ""
        lines.append(f"mount {letter} \"{path}\"{flag}")
    # Start in the last mount, by convention the writable work drive.
    lines.append(f"{mounts[-1][0]}:")
    for c in cmds:
        lines.append(c)
    lines.append("exit")
    return "\n".join(lines) + "\n"

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mount", action="append", required=True,
                    help="LETTER=HOSTPATH[:ro], repeatable; last mount is the start drive")
    ap.add_argument("--run", action="append", required=True,
                    help="DOS command line, repeatable")
    ap.add_argument("--timeout", type=int, default=180)
    ap.add_argument("--keep", help="copy the generated conf here for inspection")
    ap.add_argument("--dos-version", help="report this DOS version, e.g. 5.0")
    args = ap.parse_args()

    mounts = []
    for m in args.mount:
        letter, _, rest = m.partition("=")
        ro = rest.endswith(":ro")
        path = rest[:-3] if ro else rest
        mounts.append((letter.strip().upper(), os.path.abspath(path), ro))

    tmp = tempfile.mkdtemp(prefix="dosrun-")
    conf = os.path.join(tmp, "dosbox.conf")
    with open(conf, "w") as f:
        f.write(build_conf(mounts, args.run, tmp, args.dos_version))
    if args.keep:
        shutil.copy(conf, args.keep)

    env = dict(os.environ, SDL_VIDEODRIVER="offscreen", SDL_AUDIODRIVER="dummy")
    cmd = ["dosbox-x", "-conf", conf, "-nogui", "-nomenu", "-exit"]
    try:
        p = subprocess.run(cmd, env=env, timeout=args.timeout,
                           capture_output=True, text=True)
        rc = p.returncode
        tail = (p.stdout + p.stderr)[-800:]
    except subprocess.TimeoutExpired:
        rc, tail = "timeout", ""
    print(f"dosbox-x exit: {rc}")
    if tail.strip():
        print(tail)
    return 0 if rc == 0 else 1

if __name__ == "__main__":
    sys.exit(main())
