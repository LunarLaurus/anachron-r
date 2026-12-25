/* kwajx: expand a Microsoft KWAJ-compressed install-disk file (for example LINK.EX$).
 * Usage: kwajx INPUT OUTDIR
 * Writes OUTDIR/<original name from the KWAJ header>, or the input basename when the
 * header has no name. Prints the header name, compression type and output size.
 * Uses libmspack (see scripts/fetch_toolset.py for the build line). */
#include <stdio.h>
#include <string.h>
#include <sys/stat.h>
#ifdef _WIN32
#include <direct.h>
#endif
#include <mspack.h>

int main(int argc, char **argv) {
    if (argc != 3) { fprintf(stderr, "usage: kwajx INPUT OUTDIR\n"); return 2; }
    struct mskwaj_decompressor *d = mspack_create_kwaj_decompressor(NULL);
    if (!d) { fprintf(stderr, "cannot create KWAJ decompressor\n"); return 1; }
    struct mskwajd_header *h = d->open(d, argv[1]);
    if (!h) { fprintf(stderr, "not a KWAJ file or unreadable: %s\n", argv[1]); mspack_destroy_kwaj_decompressor(d); return 1; }
    const char *name = h->filename;
    char fallback[512];
    if (!name || !*name) {
        const char *base = strrchr(argv[1], '/');
        const char *back = strrchr(argv[1], '\\');
        if (back && (!base || back > base)) base = back;
        snprintf(fallback, sizeof fallback, "%s", base ? base + 1 : argv[1]);
        name = fallback;
    }
#ifdef _WIN32
    _mkdir(argv[2]);
#else
    mkdir(argv[2], 0755);
#endif
    char out[1024];
    snprintf(out, sizeof out, "%s/%s", argv[2], name);
    int err = d->extract(d, h, out);
    d->close(d, h);
    mspack_destroy_kwaj_decompressor(d);
    if (err) { fprintf(stderr, "extract failed (error %d) for %s\n", err, argv[1]); return 1; }
    struct stat st; stat(out, &st);
    printf("%s -> %s (%ld bytes)\n", argv[1], out, (long)st.st_size);
    return 0;
}
