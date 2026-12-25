#include "vm.h"

/* Values are kept inside +/- 2^29, so a sum of two of them fits in 32 bits */
#define VMLIM 536870912L

static long read_imm(const unsigned char *p)
{
    unsigned long u = ((unsigned long)p[0] << 24) | ((unsigned long)p[1] << 16)
                      | ((unsigned long)p[2] << 8) | (unsigned long)p[3];

    if (u & 0x80000000UL)
        return -(long)((~u & 0xffffffffUL) + 1UL);
    return (long)u;
}

static long read_addr(const unsigned char *p)
{
    return (long)(((unsigned long)p[0] << 8) | (unsigned long)p[1]);
}

static int in_range(long v)
{
    return v <= VMLIM && v >= -VMLIM;
}

/* Pops the two operands of a binary operation. The result is then
   written to the new top of the stack. */
static int bin_args(struct vm *m, long *a, long *b)
{
    if (m->sp < 2)
        return 0;
    *a = m->stack[m->sp - 2];
    *b = m->stack[m->sp - 1];
    m->sp--;
    return 1;
}

static int push(struct vm *m, long v)
{
    if (m->sp >= VM_STACK)
        return 0;
    m->stack[m->sp++] = v;
    return 1;
}

/* The dispatch is one switch over dense opcode values. Each case either
   returns an error or advances pc by the length of its instruction. */
int vm_run(const unsigned char *code, long len, struct vm *m, long maxsteps)
{
    long a, b, r, target;
    int slot;

    m->pc = 0L;
    m->sp = 0;
    m->rp = 0;
    m->nout = 0;
    m->steps = 0L;
    for (;;) {
        if (m->pc < 0L || m->pc >= len)
            return VM_RUNOFF;
        if (++m->steps > maxsteps)
            return VM_STEPS;
        switch (code[m->pc]) {
        case OP_HALT:
            return VM_OK;
        case OP_PUSH:
            r = read_imm(code + m->pc + 1);
            if (!in_range(r) || !push(m, r))
                return VM_OVERFLOW;
            m->pc += 5;
            break;
        case OP_DROP:
            if (m->sp < 1)
                return VM_UNDERFLOW;
            m->sp--;
            m->pc++;
            break;
        case OP_DUP:
            if (m->sp < 1)
                return VM_UNDERFLOW;
            if (!push(m, m->stack[m->sp - 1]))
                return VM_OVERFLOW;
            m->pc++;
            break;
        case OP_SWAP:
            if (m->sp < 2)
                return VM_UNDERFLOW;
            a = m->stack[m->sp - 1];
            m->stack[m->sp - 1] = m->stack[m->sp - 2];
            m->stack[m->sp - 2] = a;
            m->pc++;
            break;
        case OP_ADD:
            if (!bin_args(m, &a, &b))
                return VM_UNDERFLOW;
            r = a + b;
            if (!in_range(r))
                return VM_OVERFLOW;
            m->stack[m->sp - 1] = r;
            m->pc++;
            break;
        case OP_SUB:
            if (!bin_args(m, &a, &b))
                return VM_UNDERFLOW;
            r = a - b;
            if (!in_range(r))
                return VM_OVERFLOW;
            m->stack[m->sp - 1] = r;
            m->pc++;
            break;
        case OP_MUL:
            if (!bin_args(m, &a, &b))
                return VM_UNDERFLOW;
            if (!in_range(a) || !in_range(b))
                return VM_OVERFLOW;
            /* test before multiplying, so the product cannot wrap */
            if (a != 0L && (b > VMLIM / (a < 0L ? -a : a)
                            || b < -(VMLIM / (a < 0L ? -a : a))))
                return VM_OVERFLOW;
            m->stack[m->sp - 1] = a * b;
            m->pc++;
            break;
        case OP_DIV:
        case OP_MOD:
            if (!bin_args(m, &a, &b))
                return VM_UNDERFLOW;
            if (b == 0L)
                return VM_DIVZERO;
            if (a < 0L || b < 0L)
                return VM_DOMAIN;
            r = (code[m->pc] == OP_DIV) ? a / b : a % b;
            m->stack[m->sp - 1] = r;
            m->pc++;
            break;
        case OP_NEG:
            if (m->sp < 1)
                return VM_UNDERFLOW;
            m->stack[m->sp - 1] = -m->stack[m->sp - 1];
            m->pc++;
            break;
        case OP_LT:
            if (!bin_args(m, &a, &b))
                return VM_UNDERFLOW;
            m->stack[m->sp - 1] = a < b ? 1L : 0L;
            m->pc++;
            break;
        case OP_EQ:
            if (!bin_args(m, &a, &b))
                return VM_UNDERFLOW;
            m->stack[m->sp - 1] = a == b ? 1L : 0L;
            m->pc++;
            break;
        case OP_JMP:
            target = read_addr(code + m->pc + 1);
            if (target >= len)
                return VM_RUNOFF;
            m->pc = target;
            break;
        case OP_JZ:
        case OP_JNZ:
            if (m->sp < 1)
                return VM_UNDERFLOW;
            target = read_addr(code + m->pc + 1);
            if (target >= len)
                return VM_RUNOFF;
            a = m->stack[--m->sp];
            if ((a == 0L) == (code[m->pc] == OP_JZ))
                m->pc = target;
            else
                m->pc += 3;
            break;
        case OP_LOAD:
            slot = code[m->pc + 1];
            if (slot >= VM_SLOTS)
                return VM_BADOP;
            if (!push(m, m->slot[slot]))
                return VM_OVERFLOW;
            m->pc += 2;
            break;
        case OP_STORE:
            slot = code[m->pc + 1];
            if (slot >= VM_SLOTS)
                return VM_BADOP;
            if (m->sp < 1)
                return VM_UNDERFLOW;
            m->slot[slot] = m->stack[--m->sp];
            m->pc += 2;
            break;
        case OP_PRINT:
            if (m->sp < 1)
                return VM_UNDERFLOW;
            if (m->nout >= VM_OUT)
                return VM_OVERFLOW;
            m->out[m->nout++] = m->stack[--m->sp];
            m->pc++;
            break;
        case OP_CALL:
            target = read_addr(code + m->pc + 1);
            if (m->rp >= VM_RSTACK)
                return VM_OVERFLOW;
            if (target >= len)
                return VM_RUNOFF;
            m->rstack[m->rp++] = m->pc + 3;
            m->pc = target;
            break;
        case OP_RET:
            if (m->rp < 1)
                return VM_UNDERFLOW;
            m->pc = m->rstack[--m->rp];
            break;
        default:
            return VM_BADOP;
        }
    }
}

const char *vm_errname(int e)
{
    static const char *const names[] = {
        "ok", "stack underflow", "stack or output overflow",
        "bad opcode", "divide by zero", "negative operand",
        "step limit reached", "ran off the end of the code"
    };

    if (e < 0 || e > VM_RUNOFF)
        return "unknown";
    return names[e];
}
