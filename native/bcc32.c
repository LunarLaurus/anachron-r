/* bcc32 [options] files...   run the recompiled Borland C++ command-line compiler in the current directory.
 * BORLAND or TOOLSET names your own Borland install (the folder holding BIN, INCLUDE and LIB); by default "toolset-bc"
 * beside the program. It is mapped as C:, the current directory as D:. */
#include <stdio.h>
#include <stdlib.h>
#include "host.h"
#include "util.h"
#ifdef _WIN32
#include <io.h>
#include <fcntl.h>
#endif
int run_pass(const char *name, const char *cmdline);
extern int host_windows_x87;
extern int host_keep_case;
/* BCC32 without -c starts TLINK32, which is not recompiled yet. */
int spawn(const char *tool, const char *tail, const char *envhex) { (void)tail; (void)envhex; die("BCC32 wants to run %s, which is not part of this build: compile with -c", tool); return 250; }
/* Imported by host.c's process spawning; BCC32 -c starts no 16-bit tools. */
int run_dos16(const char *tool, const char *tail) { (void)tool; (void)tail; die("16-bit tools are not part of this build"); return 250; }

int main(int argc, char **argv) {
    static char line[4096]; size_t n; int k;
#ifdef _WIN32
    for (k = 0; k < 3; k++) _setmode(k, _O_BINARY);
#endif
    toolset = getenv("BORLAND");
    if (!toolset) toolset = getenv("TOOLSET");
    if (!toolset) die("set BORLAND to your Borland C++ folder (the one containing BIN)");
    host_windows_x87 = 1; host_keep_case = 1; keep_spelling(argc, argv);
    n = (size_t)snprintf(line, sizeof line, "C:\\BIN\\BCC32.EXE");
    for (k = 1; k < argc; k++) {
        n += (size_t)snprintf(line + n, sizeof line - n, " %s", argv[k]);
        if (n >= sizeof line) die("command line too long; use a response file");
    }
    return run_pass("BCC32", line);
}
