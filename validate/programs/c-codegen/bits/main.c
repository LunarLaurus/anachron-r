/* corpus: bit fields and packed flags
   exercises: unsigned bit fields that share one word, a signed bit field holding negative values, an array of
   structures with bit fields, masks and shifts over the same fields, a field set through a pointer
   the fields of each structure add to 8 bits or less, so no field straddles a word
   needs: c89
   bits: 16 32 */
#include <stdio.h>

struct flags {
    unsigned int mode : 3;
    unsigned int level : 4;
    unsigned int on : 1;
};

struct signed_field {
    int small : 4;
    unsigned int tag : 2;
};

static struct flags table[4];

static unsigned int pack(const struct flags *f)
{
    return (unsigned int)f->mode | ((unsigned int)f->level << 3) | ((unsigned int)f->on << 7);
}

int main(void)
{
    struct flags one;
    struct signed_field s;
    int i;

    one.mode = 5;
    one.level = 9;
    one.on = 1;
    printf("packed %u\n", pack(&one));
    one.mode += 2;
    printf("after add mode %u level %u on %u\n", one.mode, one.level, one.on);

    for (i = 0; i < 4; i++) {
        table[i].mode = (unsigned int)i;
        table[i].level = (unsigned int)(15 - i * 4);
        table[i].on = (unsigned int)(i & 1);
    }
    for (i = 0; i < 4; i++)
        printf("entry %d packed %u\n", i, pack(&table[i]));

    s.small = -3;
    s.tag = 3;
    printf("signed %d tag %u\n", s.small, s.tag);
    s.small = 7;
    printf("signed max %d\n", s.small);
    s.small = -8;
    printf("signed min %d\n", s.small);
    {
        struct signed_field *p = &s;
        p->tag = 1;
        printf("through pointer tag %u small %d\n", p->tag, p->small);
    }
    return 0;
}
