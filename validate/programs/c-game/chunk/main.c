/* corpus: chunked binary container written and read back in memory, with big-endian fields, tagged unions and an Adler-32 check
   exercises: byte-wise shifts and masks, back-patched length fields, tagged union values,
              nested chunk walks with bounds checks, goto-based error exit,
              signed values sign-extended from 16 bits, static buffers
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "chunk.h"

#define NITEMS 5

static struct cwriter w;
static int fails = 0;

static void expect(const char *what, long got, long want)
{
    if (got != want) fails++;
    printf("%-26s got %ld want %ld %s\n", what, got, want,
           (got == want) ? "ok" : "BAD");
}

/* Reads one chunk header at *pos. Returns 1 with the tag and payload length,
   0 at the end of the region, -1 if the header or payload runs past it. */
static int read_chunk(const unsigned char *buf, long limit, long *pos, char *tag, long *plen)
{
    long p = *pos;
    unsigned long n;
    int k;

    if (p >= limit)
        return 0;
    if (p + 8 > limit)
        return -1;
    for (k = 0; k < 4; k++)
        tag[k] = (char)buf[p + k];
    tag[4] = '\0';
    n = get_u32(buf + p + 4);
    if (n > (unsigned long)(limit - p - 8))
        return -1;
    *plen = (long)n;
    *pos = p + 8;
    return 1;
}

static long decode_signed_id(const unsigned char *p)
{
    long v = (long)get_u16(p);

    return (v >= 0x8000L) ? v - 0x10000L : v;
}

/* Writes the file. The group payload is also summed into a SUM chunk. */
static void build_file(void)
{
    long m, mg, i, id;
    unsigned long sum;
    struct cvalue cv;

    cw_init(&w);
    m = cw_open(&w, "HEAD");
    cw_u16(&w, 3UL);
    cw_u32(&w, NITEMS);
    cw_close(&w, m);
    mg = cw_open(&w, "GRP1");
    for (i = 0; i < NITEMS; i++) {
        id = i * 700L - 1400L;
        m = cw_open(&w, "ITEM");
        cw_u16(&w, (unsigned long)(id + 65536L) & 0xffffUL);
        if (i & 1) {
            cv.kind = KIND_UNSIGNED;
            cv.v.u = 4000000000UL + (unsigned long)i;
        } else {
            cv.kind = KIND_SIGNED;
            cv.v.s = (i - 2) * 123456L;
        }
        cw_value(&w, &cv);
        cw_u8(&w, (unsigned long)(i * 3));
        cw_close(&w, m);
    }
    cw_close(&w, mg);
    sum = adler32(w.buf + mg + 4, w.len - (mg + 4));
    m = cw_open(&w, "SUM ");
    cw_u32(&w, sum);
    cw_close(&w, m);
    m = cw_open(&w, "TAIL");
    cw_close(&w, m);
}

/* Walks the file and decodes it again. Returns the number of problems. */
static int verify_file(const unsigned char *buf, long total)
{
    char tag[5];
    long pos = 0L, plen, gpos, gend, ipos, ilen, items = 0L, bad = 0L;
    unsigned long sum;
    struct cvalue cv;
    long id, want;
    int r;

    r = read_chunk(buf, total, &pos, tag, &plen);
    if (r != 1 || tag[0] != 'H' || get_u16(buf + pos) != 3UL)
        goto corrupt;
    pos += plen;
    r = read_chunk(buf, total, &pos, tag, &plen);
    if (r != 1 || tag[3] != '1')
        goto corrupt;
    gpos = pos;
    gend = pos + plen;
    ipos = gpos;
    while ((r = read_chunk(buf, gend, &ipos, tag, &ilen)) == 1) {
        const unsigned char *p = buf + ipos;

        id = decode_signed_id(p);
        cv.kind = p[2];
        if (cv.kind == KIND_SIGNED) {
            cv.v.s = (long)get_u32(p + 3) - 0x40000000L;
            want = (items - 2) * 123456L;
        } else {
            cv.v.u = get_u32(p + 3);
            want = 0L;
        }
        if (id != items * 700L - 1400L || p[7] != (unsigned char)(items * 3))
            bad++;
        if (cv.kind == KIND_SIGNED && cv.v.s != want)
            bad++;
        if (cv.kind == KIND_UNSIGNED && cv.v.u != 4000000000UL + (unsigned long)items)
            bad++;
        items++;
        ipos += ilen;
    }
    if (r != 0)
        goto corrupt;
    if (items != NITEMS)
        bad++;
    pos = gend;
    r = read_chunk(buf, total, &pos, tag, &plen);
    sum = get_u32(buf + pos);
    printf("decoded %ld items, group sum %lu\n", items, sum);
    if (sum != adler32(buf + gpos, gend - gpos))
        bad++;
    pos += plen;
    r = read_chunk(buf, total, &pos, tag, &plen);
    if (r != 1 || tag[0] != 'T')
        goto corrupt;
    return (int)bad;
corrupt:
    printf("file is corrupt at offset %ld\n", pos);
    return 1;
}

static void small_tests(void)
{
    struct cwriter t;

    cw_init(&t);
    cw_u32(&t, 0x01020304UL);
    expect("u32 byte 0", (long)t.buf[0], 1L);
    expect("u32 byte 3", (long)t.buf[3], 4L);
    expect("adler Wikipedia", (long)adler32((const unsigned char *)"Wikipedia", 9),
           0x11E60398L);
}

int main(void)
{
    small_tests();
    build_file();
    expect("no overflow", (long)w.overflow, 0L);
    fails += verify_file(w.buf, w.len);
    expect("truncated file", (long)(verify_file(w.buf, w.len - 3) != 0), 1L);
    if (fails == 0) {
        printf("chunk: all checks passed\n");
        return 0;
    }
    printf("chunk: %d check(s) FAILED\n", fails);
    return 1;
}
