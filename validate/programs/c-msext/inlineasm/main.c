/* corpus: inline assembly in a C function, Microsoft syntax (_asm blocks)
   exercises: an _asm block that moves values through the accumulator and adds one, a block that reads a local
   variable by name, a block that uses the x87 stack (fld, fstp), a function returning the value left in ax
   compile only: no expected output is kept, because gcc cannot take _asm blocks. Run the original and the recompiled
   program and compare them. Takes only the Microsoft compilers that accept _asm (16 and 32 bit).
   needs: c89-msasm
   bits: 16 32 */
#include <stdio.h>

static int add_in_asm(int a, int b)
{
    int r = 0;

    _asm {
        mov ax, a
        add ax, b
        mov r, ax
    }
    return r;
}

static long read_local(void)
{
    long v = 1234L;
    long out = 0L;

    _asm {
        mov ax, word ptr v
        mov word ptr out, ax
    }
    return out;
}

int main(void)
{
    double d = 2.5, e = 0.0;

    printf("add %d\n", add_in_asm(40, 2));
    printf("read %ld\n", read_local());
    _asm {
        fld qword ptr d
        fstp qword ptr e
    }
    printf("fpu copy %.2f\n", e);
    return 0;
}
