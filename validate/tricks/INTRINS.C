/* Trick: intrinsic functions enabled with #pragma intrinsic under /Oi.
 * Why: programmers compiled hot loops with /Oi so memcpy, strlen, _rotl and inp/outp were expanded inline.
 *      Port I/O intrinsics were the usual way to talk to 1990-1993 sound and graphics cards from C.
 */
#include <conio.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>

#pragma intrinsic(memcpy, memset, strlen, _rotl, _rotr, inp, outp)

static char text[32];

int main(int argc, char **argv)
{
    char buf[32];
    unsigned int rot;
    int port;
    size_t n;

    memset(buf, 0, sizeof(buf));
    memcpy(buf, "game intrinsics", 15);
    n = strlen(buf);
    rot = _rotl(0x8001U, 3);
    rot = _rotr(rot, 1);
    port = 0;
    if (argc > 100) {
        port = inp(0x3DA);
        outp(0x3C8, port);
    }
    strcpy(text, buf);
    printf("len %u rot %04X text %s port %d\n", (unsigned)n, rot, text, port);
    return (int)(n & 0x7F);
}
