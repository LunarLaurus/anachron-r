#ifndef HOST_H
#define HOST_H
#include <stdint.h>
#include <stddef.h>
typedef struct { uint32_t slot; uint32_t ordinal; } Import;
typedef struct { const char *name; int (*hot)(void *); int (*cold)(void *); const Import *imp; int nimp; } Pass;
extern const Pass passes[]; extern const int npasses;
typedef struct { uint32_t ordinal; const char *name; } Export;
extern const Export exports_[]; extern const int nexports;
/* shared helpers (host.c) */
extern int host_new_case;
void keep_spelling(int argc, char **argv);
extern const char *toolset;                 /* mapped as C:; the current directory is D: */
uint64_t host_file_time(const char *path, int fd);      /* Windows only */
void host_path(const char *dos, char *out, size_t n);
int host_absolute(const char *path);                   /* a path of the host, outside C: and D: */
int host_above(const char *path, char *full, size_t n);  /* a relative path that climbs above D:, in full */
size_t default_env(uint8_t *out, size_t max);          /* a tool's environment when it was started by the user */
int host_same_file(const char *a, const char *b);
int wild_match(const char *pattern, const char *name);
int spawn(const char *tool, const char *tail, const char *envhex);
char *env_to_hex(const uint8_t *block, size_t n);
size_t env_from_hex(const char *hex, uint8_t *out, size_t max);
int run_dos16(const char *tool, const char *tail);
const char *find_toolset(const char *argv0, const char *folder);
void die(const char *fmt, ...);
#endif
