#!/usr/bin/env python3
"""Run a DOS toolchain command on a source folder inside DOSBox-X, reproducibly.

Usage:
  dosbuild.py --toolset DIR --src DIR --out DIR --cmd 'C:\\BIN\\CL.EXE /c HELLO.C'
              [--env INCLUDE=C:\\INCLUDE] [--dos-version 5.0] [--twice] [--timeout 300]

What it does:
  1. Copies --src into a fresh work folder, so the source tree is never written.
  2. Mounts --toolset read-only as C: and the work folder as D:.
  3. Runs --cmd (repeatable) with the given environment variables set.
  4. Copies outputs (new or changed files) and the DOS log to --out.
  5. Writes manifest.txt with sha256 and the OMF or EXE identity of each output.
  6. With --twice, repeats the run in a second fresh folder and reports whether every
     output matches, which is the determinism check the oracle approach depends on.
"""
import argparse, hashlib, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

def run_once(toolset, src, cmds, envs, dos_ver, timeout, work, cpu_opts=()):
    shutil.copytree(src, work, dirs_exist_ok=True)
    before = {f: os.path.getmtime(os.path.join(work, f))
              for f in os.listdir(work) if os.path.isfile(os.path.join(work, f))}
    lines = ["[sdl]", "fullscreen=false", "[dosbox]", "[cpu]", "cycles=max"]
    lines += list(cpu_opts)
    if dos_ver:
        lines += ["[dos]", f"ver={dos_ver}"]
    lines.append("[autoexec]")
    lines.append(f'mount C "{toolset}" -ro')
    lines.append(f'mount D "{work}"')
    lines.append("D:")
    for e in envs:
        lines.append(f"SET {e}")
    lines.append("SET TMP=D:\\")
    for c in cmds:
        lines.append(c)
    lines.append("exit")
    conf = os.path.join(work + "-conf", "dosbox.conf")
    os.makedirs(os.path.dirname(conf), exist_ok=True)
    open(conf, "w").write("\n".join(lines) + "\n")
    env = dict(os.environ, SDL_VIDEODRIVER="offscreen", SDL_AUDIODRIVER="dummy")
    try:
        p = subprocess.run(["dosbox-x", "-conf", conf, "-nogui", "-nomenu", "-exit"],
                           env=env, timeout=timeout, capture_output=True, text=True)
        status = p.returncode
    except subprocess.TimeoutExpired:
        status = "timeout"
    outputs = {}
    for f in os.listdir(work):
        p2 = os.path.join(work, f)
        if os.path.isfile(p2) and (f not in before or os.path.getmtime(p2) != before[f]):
            outputs[f] = p2
    return status, outputs

def identity(path):
    d = open(path, 'rb').read()
    if d[:1] in (b'\x80', b'\x82'):  # THEADR or LHEADR
        return "OMF object"
    if d[:2] == b'MZ':
        ne = int.from_bytes(d[0x3C:0x40], 'little')
        if d[ne:ne+2] == b'NE': return "NE image (linker %d.%02d)" % (d[ne+2], d[ne+3])
        if d[ne:ne+2] == b'PE': return "PE image"
        return "MZ image"
    return "other"

def sha(path):
    return hashlib.sha256(open(path, 'rb').read()).hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--toolset', required=True)
    ap.add_argument('--src', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--cmd', action='append', required=True)
    ap.add_argument('--env', action='append', default=[])
    ap.add_argument('--dos-version')
    ap.add_argument('--timeout', type=int, default=300)
    ap.add_argument('--twice', action='store_true')
    ap.add_argument('--cpu', action='append', default=[], help="extra [cpu] line, e.g. cputype=386")
    a = ap.parse_args()

    runs = []
    for i in range(2 if a.twice else 1):
        base = tempfile.mkdtemp(prefix="dosbuild-run%d-" % i)
        work = os.path.join(base, "work")
        status, outs = run_once(os.path.abspath(a.toolset), os.path.abspath(a.src),
                                a.cmd, a.env, a.dos_version, a.timeout, work, a.cpu)
        runs.append((status, outs, base))
        print("run %d: dosbox-x status=%s outputs=%d (%s)" % (i + 1, status, len(outs), base))

    os.makedirs(a.out, exist_ok=True)
    status, outs, base = runs[0]
    lines = ["toolset: %s" % os.path.abspath(a.toolset), "src: %s" % os.path.abspath(a.src),
             "cmds: %s" % a.cmd, "env: %s" % a.env, "dos_version: %s" % a.dos_version, ""]
    for name in sorted(outs):
        dst = os.path.join(a.out, name)
        shutil.copy(outs[name], dst)
        lines.append("%-16s %s  %-24s %s" % (name, sha(dst), identity(dst), os.path.getsize(dst)))
    if a.twice:
        _, outs2, _ = runs[1]
        same = set(outs) == set(outs2) and all(sha(outs[k]) == sha(outs2[k]) for k in outs)
        lines += ["", "determinism (two runs): " + ("IDENTICAL" if same else "DIFFER")]
        print("determinism (two runs):", "IDENTICAL" if same else "DIFFER")
    open(os.path.join(a.out, "manifest.txt"), "w").write("\n".join(lines) + "\n")
    print("wrote", len(outs), "outputs and manifest to", a.out)
    for _, _, b in runs:
        shutil.rmtree(b, ignore_errors=True)
    return 0

if __name__ == "__main__":
    sys.exit(main())
