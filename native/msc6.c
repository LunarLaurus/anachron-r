/* msc6 [CL options] files...   run the recompiled Microsoft C 6.00 driver in the current directory.
 * MSC6_TOOLSET or TOOLSET names the original compiler directory (BIN, INCLUDE); by default "toolset-msc6" beside the program. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "host.h"
#include "util.h"
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
extern const char *dos16_env;                /* extra NAME=VALUE strings (native/dos16.c) */
/* is this argument /c (or -c)? CL then stops at the object and needs no LIB */
static int compile_only(const char *s) { return (*s == '/' || *s == '-') && !strcmp(s + 1, "c"); }
int main(int argc, char **argv) {
    int link = 1;
    static char tail[2048]; size_t n = 0; int k;
#ifdef _WIN32
    for (k = 0; k < 3; k++) _setmode(k, _O_BINARY);
#endif
    toolset = getenv("MSC6_TOOLSET");                        /* its own name: msc7 may sit in the same folder */
    if (!toolset) toolset = getenv("TOOLSET");
    if (!toolset) toolset = find_toolset(argv[0], "toolset-msc6");
    if (!toolset) die("set MSC6_TOOLSET to the C 6.00A directory (the one containing BIN), or put it beside this program as 'toolset-msc6'");
    for (k = 1; k < argc; k++) {
        n += (size_t)snprintf(tail + n, sizeof tail - n, "%s%s", k > 1 ? " " : "", argv[k]);
        if (n > 125) die("command line longer than DOS allows (125 characters)");
    }
    /* A link needs LIB, as a C 6.00A setup sets it. A compile keeps the environment without it: its length decides where
     * DOS loads the passes, and C 6.00 sizes its pools from the memory left (docs/quirks.md). */
    for (k = 1; k < argc; k++)
        if (compile_only(argv[k])) link = 0;
    if (link) dos16_env = "LIB=C:\\LIB\0";
    return run_dos16("CL", tail);
}
