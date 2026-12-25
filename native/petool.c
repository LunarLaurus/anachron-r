/* Generic native host for one Win32 command-line tool from your own install; tools/recompile.py builds it with tool.h.
 * TOOLSET names that install (mapped as C:), the current directory is D:. */
#include <stdio.h>
#include <stdlib.h>
#include "host.h"
#include "util.h"
#include "tool.h"
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
int run_pass(const char *name, const char *cmdline);
extern int host_windows_x87;
extern int host_keep_case;
int spawn(const char *tool, const char *tail, const char *envhex) { (void)tail; (void)envhex; die("%s wants to run %s, which is not part of this build", TOOL_NAME, tool); return 250; }
int run_dos16(const char *tool, const char *tail) { (void)tool; (void)tail; die("16-bit tools are not part of this build"); return 250; }
int main(int argc, char **argv) {
    static char line[4096]; size_t n; int k;
#ifdef _WIN32
    for (k = 0; k < 3; k++) _setmode(k, _O_BINARY);
#endif
    toolset = getenv("TOOLSET");
    if (!toolset) toolset = find_toolset(argv[0], "toolset");
    if (!toolset) die("set TOOLSET to your install (the folder holding BIN)");
    host_windows_x87 = 1; host_keep_case = TOOL_KEEP_CASE;
    n = (size_t)snprintf(line, sizeof line, "C:\\BIN\\%s.EXE", TOOL_NAME);
    for (k = 1; k < argc; k++) {
        n += (size_t)snprintf(line + n, sizeof line - n, " %s", argv[k]);
        if (n >= sizeof line) die("command line too long; use a response file");
    }
    return run_pass(TOOL_NAME, line);
}
