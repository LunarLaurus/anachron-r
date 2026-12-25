/* Tables a multi-module build generates (tools/recompile.py): the program and its DLLs at fixed guest bases. */
#include <stdint.h>
typedef struct { const char *file; uint32_t base; int (*hot)(void *); int (*cold)(void *); } Module;
extern const Module modules[]; extern const int nmodules;      /* modules[0] is the program */
typedef struct { const char *name; int pop; } HostFn;          /* stdcall argument bytes of the host's functions */
extern const HostFn hostfns[]; extern const int nhostfns;
