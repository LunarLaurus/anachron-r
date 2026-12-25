/* corpus: stack virtual machine with a two pass assembler and a dense switch dispatch
   exercises: dense switch on bytes with a jump table, big endian immediate
   decoding with sign handling, two pass label resolution, struct of arrays for
   machine state, call and return through a return stack, string tables of
   names indexed by enum values, error paths that stop the machine early
   needs: c89
   bits: 16 32 */
#include <stdio.h>
#include "vm.h"

#define NELEM(a) ((int)(sizeof(a) / sizeof((a)[0])))

static struct vm machine;
static unsigned char code[VM_CODE];
static int fails = 0;

static const char *prog_fact[] = {
    "push 1", "store 0", "push 10", "store 1",
    "loop:", "load 1", "jz done", "load 0", "load 1", "mul", "store 0",
    "load 1", "push 1", "sub", "store 1", "jmp loop",
    "done:", "load 0", "print", "halt"
};

static const char *prog_fib[] = {
    "push 0", "store 0", "push 1", "store 1", "push 0", "store 2",
    "top:", "load 2", "push 10", "lt", "jz end",
    "load 0", "print",
    "load 0", "load 1", "add", "load 1", "store 0", "store 1",
    "load 2", "push 1", "add", "store 2", "jmp top",
    "end:", "halt"
};

/* sq is placed after halt, and the loop calls it six times in all */
static const char *prog_sq[] = {
    "push 0", "store 3", "push 1", "store 2",
    "top:", "load 2", "push 6", "lt", "jz end",
    "load 2", "call sq", "load 3", "add", "store 3",
    "load 2", "push 1", "add", "store 2", "jmp top",
    "end:", "load 3", "print", "halt",
    "sq:", "dup", "mul", "ret"
};

/* ; comments and every opcode group: stack, arithmetic, compare, jumps */
static const char *prog_dense[] = {
    "; remainder and quotient of 17 by 5",
    "push 17", "push 5", "mod", "print",
    "push 17", "push 5", "div", "print",
    "push 4", "neg", "push 9", "swap", "sub", "print",
    "push 7", "push 7", "eq", "print",
    "push 1", "jnz skip", "push 999", "print",
    "skip:",
    "push 6", "dup", "mul", "print",
    "push 42", "push 1", "drop", "print",
    "halt"
};

static const char *prog_under[] = { "push 1", "add", "halt" };
static const char *prog_divz[] = { "push 1", "push 0", "div", "halt" };
static const char *prog_spin[] = { "top:", "jmp top" };
static const char *prog_badmn[] = { "push 1", "frob 3", "halt" };
static const char *prog_nolbl[] = { "jmp nowhere", "halt" };

static const long want_fact[] = { 3628800L };
static const long want_fib[] = { 0L, 1L, 1L, 2L, 3L, 5L, 8L, 13L, 21L, 34L };
static const long want_sq[] = { 55L };
static const long want_dense[] = { 2L, 3L, 13L, 1L, 36L, 42L };

static void report_outputs(const char *name)
{
    int i;

    printf("%-10s out:", name);
    for (i = 0; i < machine.nout; i++)
        printf(" %ld", machine.out[i]);
}

/* Assembles and runs a program, then compares its output with want */
static void run_good(const char *name, const char *const *lines, int nlines,
                     const long *want, int nwant)
{
    long len = 0L;
    int errline = 0, rc, i, same;

    rc = vm_assemble(lines, nlines, code, (long)VM_CODE, &len, &errline);
    if (rc != ASM_OK) {
        printf("%-10s assembler error on line %d: %s\n", name, errline,
               asm_errname(rc));
        fails++;
        return;
    }
    rc = vm_run(code, len, &machine, 100000L);
    report_outputs(name);
    same = rc == VM_OK && machine.nout == nwant;
    for (i = 0; same && i < nwant; i++)
        same = machine.out[i] == want[i];
    printf("  %d bytes, %ld steps, %s\n", (int)len, machine.steps,
           same ? "ok" : "FAIL");
    if (!same) {
        printf("  stopped with: %s\n", vm_errname(rc));
        fails++;
    }
}

/* Expects the assembler or the machine to stop with a given error */
static void run_bad_asm(const char *name, const char *const *lines, int nlines,
                        int want)
{
    long len = 0L;
    int errline = 0, rc;

    rc = vm_assemble(lines, nlines, code, (long)VM_CODE, &len, &errline);
    printf("%-10s assembler stops at line %d: %s\n", name, errline,
           asm_errname(rc));
    if (rc != want) {
        fails++;
        printf("  FAIL, wanted %s\n", asm_errname(want));
    }
}

static void run_bad_vm(const char *name, const char *const *lines, int nlines,
                       int want, long maxsteps)
{
    long len = 0L;
    int errline = 0, rc, got;

    rc = vm_assemble(lines, nlines, code, (long)VM_CODE, &len, &errline);
    if (rc != ASM_OK) {
        printf("%-10s assembler error on line %d\n", name, errline);
        fails++;
        return;
    }
    got = vm_run(code, len, &machine, maxsteps);
    printf("%-10s machine stops: %s after %ld steps\n", name, vm_errname(got),
           machine.steps);
    if (got != want) {
        fails++;
        printf("  FAIL, wanted %s\n", vm_errname(want));
    }
}

int main(void)
{
    run_good("factorial", prog_fact, NELEM(prog_fact), want_fact, NELEM(want_fact));
    run_good("fibonacci", prog_fib, NELEM(prog_fib), want_fib, NELEM(want_fib));
    run_good("squares", prog_sq, NELEM(prog_sq), want_sq, NELEM(want_sq));
    run_good("dense", prog_dense, NELEM(prog_dense), want_dense, NELEM(want_dense));
    run_bad_vm("underflow", prog_under, NELEM(prog_under), VM_UNDERFLOW, 1000L);
    run_bad_vm("divzero", prog_divz, NELEM(prog_divz), VM_DIVZERO, 1000L);
    run_bad_vm("spin", prog_spin, NELEM(prog_spin), VM_STEPS, 500L);
    run_bad_asm("badname", prog_badmn, NELEM(prog_badmn), ASM_MNEMONIC);
    run_bad_asm("nolabel", prog_nolbl, NELEM(prog_nolbl), ASM_LABEL);
    printf("%d failures\n", fails);
    return fails ? 1 : 0;
}
