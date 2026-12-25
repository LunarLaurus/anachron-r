/* Trick: __based pointers with a __segment variable.
 * Why: Microsoft C 7.0 programmers placed heaps and buffers in their own segments and addressed them with
 *      based pointers, so a pointer is only a 16-bit offset from a named segment base.
 */
#include <malloc.h>
#include <stdio.h>

__segment heapseg;
char __based(heapseg) *bufp;
int __based(void) *ip;
void __based(void) *raw;

static int __based(heapseg) *counter;

int main(void)
{
    int i;
    int total;

    heapseg = _bheapseg(512);
    bufp = (char __based(heapseg) *)_bmalloc(heapseg, 64);
    counter = (int __based(heapseg) *)_bmalloc(heapseg, sizeof(int));
    raw = _bmalloc(heapseg, sizeof(int));
    ip = (int __based(void) *)raw;
    *counter = 5;
    for (i = 0; i < 4; i++) {
        bufp[i] = (char)('a' + i);
        *counter += i;
    }
    *(heapseg :> ip) = *counter * 2;
    total = 0;
    for (i = 0; i < 4; i++) {
        total += bufp[i];
    }
    printf("total %d counter %d via %d\n", total, *counter, *(heapseg :> ip));
    printf("sizes %u %u\n", (unsigned)sizeof(bufp), (unsigned)sizeof(ip));
    _bfree(heapseg, bufp);
    _bfree(heapseg, counter);
    return *counter & 0x7F;
}
