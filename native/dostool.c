/* Generic native host for one 16-bit DOS tool from your own install; tools/recompile.py builds it with tool.h.
 * TOOLSET names that install (mapped as C:); by default "toolset" beside the program. */
#include <stdio.h>
#include <stdlib.h>
#include "host.h"
#include "util.h"
#include "tool.h"
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
extern const char *dos16_env;
int main(int argc, char **argv) {
    static char tail[2048]; size_t n = 0; int k;
#ifdef _WIN32
    for (k = 0; k < 3; k++) _setmode(k, _O_BINARY);
#endif
    toolset = getenv("TOOLSET");
    if (!toolset) toolset = find_toolset(argv[0], "toolset");
    if (!toolset) die("set TOOLSET to your install (the folder holding BIN), or put it beside this program as 'toolset'");
    for (k = 1; k < argc; k++) {
        n += (size_t)snprintf(tail + n, sizeof tail - n, "%s%s", k > 1 ? " " : "", argv[k]);
        if (n > 125) die("command line longer than DOS allows (125 characters); use a response file");
    }
    dos16_env = TOOL_ENV;
    return run_dos16(TOOL_NAME, tail);
}
