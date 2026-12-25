/* Trick: bit fields packed into a hardware status byte.
 * Why: DOS code mapped VGA, serial and keyboard status registers onto bit-field structs, one field per flag.
 *      The field layout is allocated by the compiler, so the packing and sign rules must match exactly.
 */
#include <stdio.h>

struct status {
    unsigned int ready : 1;
    unsigned int mode : 3;
    unsigned int irq : 4;
    int delta : 5;
    unsigned int flag : 1;
};

int main(void)
{
    struct status s;
    unsigned int raw;

    raw = 0xA5C3;
    s.ready = raw & 1;
    s.mode = (raw >> 1) & 7;
    s.irq = (raw >> 4) & 15;
    s.delta = -3;
    s.flag = 1;
    printf("size %u\n", (unsigned)sizeof(struct status));
    printf("fields %u %u %u %d %u\n", s.ready, s.mode, s.irq, s.delta, s.flag);
    return (int)(s.irq + s.mode);
}
