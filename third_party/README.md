# third_party

Nothing here is a copy. Each part is either a git submodule at a pinned commit or a pinned public download.

| Path | What | Licence | How it is pinned |
|---|---|---|---|
| `libmspack/` | libmspack, used for the KWAJ expander `bin/kwajx.c` | LGPL 2.1 (`libmspack/COPYING.LIB`) | submodule of https://github.com/kyz/libmspack at commit `4df0e3d2ba6557ff54574a7182888f8546815315` |

Run `git submodule update --init` after cloning. The sources `kwajx` needs are in `libmspack/libmspack/mspack/`.

The 12 source files and `COPYING.LIB` that were vendored here before were byte-for-byte equal to that commit (compared by git
blob hash), so no patch is needed.
