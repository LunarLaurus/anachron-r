# dosbox-genc

A patch for DOSBox 0.74-3 that records what a 16-bit DOS program executes and writes C for it.

- `core_normal.patch`: changes `src/cpu/core_normal.cpp` (apply with `patch -p0` inside the DOSBox source tree). It adds a
  trace hook, a coverage log and the call into the generator.
- `genc.inl`: the generator, copied to `src/cpu/` and included by the patched core.
- `COPYING`: the GNU General Public License, version 2. DOSBox is GPL-2.0-or-later and this patch modifies it, so the files in
  this folder are under the GPL and not under the Apache licence of the rest of the repository.

Environment variables read by the patched DOSBox: `DOSBOX_TRACE=<file>`, `DOSBOX_COVER=<file>`, `DOSBOX_GENC=<out.c>`,
`DOSBOX_GENC_PROG=<name>`, `DOSBOX_GENC_DB=<file>`.

Build it with `scripts/build-dosbox.sh gen` (64-bit, records and emits C) or `scripts/build-dosbox.sh x87` (32-bit, real x87,
the reference). The script takes the Debian `dosbox` source package (or `DOSBOX_SRC=dir`), applies this patch and builds with
the installed tools. The built DOSBox is a GPL-2 program; it is kept under `.deps/` and is not distributed from here.
