#ifndef VM_H
#define VM_H

/* Opcodes are numbered densely from zero, so the interpreter's switch
   becomes one table jump. Immediates are four bytes big endian, two's
   complement; addresses are two bytes; slots are one byte. */
enum vm_op {
    OP_HALT = 0, OP_PUSH, OP_DROP, OP_DUP, OP_SWAP, OP_ADD, OP_SUB,
    OP_MUL, OP_DIV, OP_MOD, OP_NEG, OP_LT, OP_EQ, OP_JMP, OP_JZ, OP_JNZ,
    OP_LOAD, OP_STORE, OP_PRINT, OP_CALL, OP_RET, OP_COUNT
};

#define VM_STACK 64
#define VM_RSTACK 16
#define VM_SLOTS 8
#define VM_OUT 32
#define VM_CODE 512

enum vm_err {
    VM_OK = 0, VM_UNDERFLOW, VM_OVERFLOW, VM_BADOP, VM_DIVZERO,
    VM_DOMAIN, VM_STEPS, VM_RUNOFF
};

enum asm_err {
    ASM_OK = 0, ASM_MNEMONIC, ASM_LABEL, ASM_OPERAND, ASM_TOOBIG
};

struct vm {
    long stack[VM_STACK];
    int sp;
    long rstack[VM_RSTACK];
    int rp;
    long slot[VM_SLOTS];
    long out[VM_OUT];
    int nout;
    long pc;
    long steps;
};

/* Assembles one instruction per line. Lines ending in ':' define labels,
   and ';' starts a comment. On success returns ASM_OK and sets *len. On
   error returns the code and sets *errline to the 1 based line number. */
int vm_assemble(const char *const *lines, int nlines, unsigned char *code,
                long cap, long *len, int *errline);

/* Runs code until HALT, an error, or maxsteps instructions */
int vm_run(const unsigned char *code, long len, struct vm *m, long maxsteps);

const char *vm_errname(int e);
const char *asm_errname(int e);

#endif
