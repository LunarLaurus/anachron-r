/* corpus: run-length and frame-delta codec for 8-bit images, with round trips and bad-stream checks
   exercises: switch on a shifted byte, byte-to-int conversions with wrap, long offsets
              into static buffers, back-to-back loops with a shared output index,
              unsigned char opcodes, early error returns
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "rle.h"

#define W 32
#define H 24
#define N (W * H)
#define NFRAMES 6

static unsigned char frames[NFRAMES][N];
static unsigned char packed[2 * N];
static unsigned char out[N];
static unsigned char dlt[N];
static int fails = 0;
static unsigned long rng_state = 88UL;

static long next_rand(long span)
{
    rng_state = (rng_state * 1103515245UL + 12345UL) & 0xffffffffUL;
    return (long)((rng_state >> 16) % (unsigned long)span);
}

static void expect(const char *what, long got, long want)
{
    if (got != want) {
        fails++;
    }
    printf("%-26s got %ld want %ld %s\n", what, got, want,
           (got == want) ? "ok" : "BAD");
}

/* A gradient with a flat sky and a noisy band, so both kinds of run show up. */
static void make_frame(unsigned char *f, int k)
{
    int x, y, v;

    for (y = 0; y < H; y++) {
        for (x = 0; x < W; x++) {
            v = (y < 8) ? 200 : (x * 5 + y * 3 + k * 4) & 0xff;
            if (y >= 14 && y < 18) {
                v = (int)next_rand(256L);
            }
            f[y * W + x] = (unsigned char)v;
        }
    }
}

static void known_tests(void)
{
    static const unsigned char aaaaa[5] = { 'A', 'A', 'A', 'A', 'A' };
    static const unsigned char abc[3] = { 'A', 'B', 'C' };
    static const unsigned char aaab[4] = { 'A', 'A', 'A', 'B' };
    static const unsigned char stream[5] = { 0x82, 'Z', 0x01, 'x', 'y' };
    long n;

    n = rle_encode(aaaaa, 5L, packed, 2L * N);
    expect("encode AAAAA length", n, 2L);
    expect("encode AAAAA opcode", (long)packed[0], 0x82L);
    n = rle_encode(abc, 3L, packed, 2L * N);
    expect("encode ABC length", n, 4L);
    n = rle_encode(aaab, 4L, packed, 2L * N);
    expect("encode AAAB opcode", (long)packed[0], 0x80L);
    expect("encode AAAB tail", (long)packed[2], 0x00L);
    n = rle_decode(stream, 5L, out, N);
    expect("decode length", n, 7L);
    expect("decode repeat", (long)out[4], (long)'Z');
    expect("decode literal", (long)out[6], (long)'y');
    expect("truncated literal", rle_decode(stream + 2, 1L, out, N), RLE_TRUNC);
    expect("output full", rle_decode(stream, 5L, out, 3L), RLE_FULL);
}

static void build_frames(void)
{
    long k;

    for (k = 0L; k < NFRAMES; k++) {
        make_frame(frames[k], (int)k);
    }
}

/* The decoder keeps its own running copy of the previous frame, so the
   stored frames stay intact for the comparison. */
static void delta_chain(void)
{
    static unsigned char cur[N];
    long k, i, n, bad = 0L, full = 0L, dsum = 0L;

    for (i = 0L; i < N; i++) {
        cur[i] = frames[0][i];
    }
    for (k = 1L; k < NFRAMES; k++) {
        delta_make(dlt, cur, frames[k], N);
        n = rle_encode(dlt, N, packed, 2L * N);
        dsum += n;
        if (n < 0L || rle_decode(packed, n, out, N) != N) {
            bad++;
            continue;
        }
        delta_apply(cur, out, N);
        for (i = 0L; i < N; i++) {
            if (cur[i] != frames[k][i]) {
                bad++;
                break;
            }
        }
    }
    printf("delta chain bytes %ld\n", dsum);
    expect("delta chain errors", bad, 0L);
    for (k = 0L; k < NFRAMES; k++) {
        full += rle_encode(frames[k], N, packed, 2L * N);
    }
    printf("full frame bytes %ld\n", full);
    expect("delta is smaller", (long)(dsum < full), 1L);
}

static void round_trips(void)
{
    long k, i, n, bad = 0L;

    for (k = 0L; k < NFRAMES; k++) {
        n = rle_encode(frames[k], N, packed, 2L * N);
        if (n < 0L || rle_decode(packed, n, out, N) != N) {
            bad++;
            continue;
        }
        for (i = 0L; i < N; i++) {
            if (out[i] != frames[k][i]) {
                bad++;
                break;
            }
        }
    }
    expect("round trip mismatches", bad, 0L);
}

/* A frame that is 10 everywhere, then 12 everywhere: every delta is 2,
   which codes as 768 = 5 * 130 + 118, so 6 repeat pairs plus nothing else. */
static void flat_delta(void)
{
    static unsigned char a[N], b[N];
    long i, n;

    for (i = 0L; i < N; i++) {
        a[i] = 10;
        b[i] = 12;
    }
    delta_make(dlt, a, b, N);
    n = rle_encode(dlt, N, packed, 2L * N);
    expect("flat delta bytes", n, 12L);
    delta_apply(a, dlt, N);
    expect("flat delta restores", (long)(a[N - 1] == b[N - 1]), 1L);
}

int main(void)
{
    known_tests();
    build_frames();
    flat_delta();
    round_trips();
    delta_chain();
    if (fails == 0) {
        printf("rle: all checks passed\n");
        return 0;
    }
    printf("rle: %d check(s) FAILED\n", fails);
    return 1;
}
