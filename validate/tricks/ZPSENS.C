/* Trick: struct layout that depends on the /Zp packing default.
 * Why: programmers rarely wrote #pragma pack in 1992 code. They relied on the default /Zp setting and
 *      on the offset of fields, so a mismatch between /Zp1 and /Zp2 silently changed the file format.
 */
#include <stdio.h>
#include <stddef.h>

struct mixed {
    char a;
    int b;
    char c;
    long d;
    char e;
};

int main(void)
{
    struct mixed m;

    m.a = 1;
    m.b = 2;
    m.c = 3;
    m.d = 4L;
    m.e = 5;
    printf("size %u\n", (unsigned)sizeof(struct mixed));
    printf("offsets %u %u %u %u\n", (unsigned)offsetof(struct mixed, b),
           (unsigned)offsetof(struct mixed, c), (unsigned)offsetof(struct mixed, d),
           (unsigned)offsetof(struct mixed, e));
    return m.a + m.b + m.c + (int)m.d + m.e;
}
