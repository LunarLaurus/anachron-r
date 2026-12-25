#include <stddef.h>
#include <string.h>
#include "vm.h"

enum operand_kind { K_NONE, K_IMM, K_ADDR, K_SLOT };

struct opdef {
    const char *name;
    int code;
    int kind;
};

/* In opcode order, so optab[code].code == code */
static const struct opdef optab[OP_COUNT] = {
    { "halt", OP_HALT, K_NONE }, { "push", OP_PUSH, K_IMM },
    { "drop", OP_DROP, K_NONE }, { "dup", OP_DUP, K_NONE },
    { "swap", OP_SWAP, K_NONE }, { "add", OP_ADD, K_NONE },
    { "sub", OP_SUB, K_NONE }, { "mul", OP_MUL, K_NONE },
    { "div", OP_DIV, K_NONE }, { "mod", OP_MOD, K_NONE },
    { "neg", OP_NEG, K_NONE }, { "lt", OP_LT, K_NONE },
    { "eq", OP_EQ, K_NONE }, { "jmp", OP_JMP, K_ADDR },
    { "jz", OP_JZ, K_ADDR }, { "jnz", OP_JNZ, K_ADDR },
    { "load", OP_LOAD, K_SLOT }, { "store", OP_STORE, K_SLOT },
    { "print", OP_PRINT, K_NONE }, { "call", OP_CALL, K_ADDR },
    { "ret", OP_RET, K_NONE }
};

#define MAXLABELS 16
#define MAXNAME 16

struct label {
    char name[MAXNAME];
    long addr;
};

static struct label labels[MAXLABELS];
static int nlabels;

static int op_size(int kind)
{
    switch (kind) {
    case K_NONE: return 1;
    case K_IMM:  return 5;
    case K_ADDR: return 3;
    default:     return 2;
    }
}

/* Copies the first word of s into w and returns the text after it */
static const char *split_word(const char *s, char *w, int cap)
{
    int n = 0;

    while (*s == ' ' || *s == '\t')
        s++;
    while (*s != '\0' && *s != ' ' && *s != '\t') {
        if (n < cap - 1)
            w[n++] = *s;
        s++;
    }
    w[n] = '\0';
    while (*s == ' ' || *s == '\t')
        s++;
    return s;
}

static const struct opdef *find_op(const char *w)
{
    int i;

    for (i = 0; i < OP_COUNT; i++) {
        if (strcmp(optab[i].name, w) == 0)
            return &optab[i];
    }
    return NULL;
}

static int parse_num(const char *s, long *v)
{
    int neg = 0, digits = 0;
    long n = 0L;

    if (*s == '-') {
        neg = 1;
        s++;
    }
    while (*s >= '0' && *s <= '9') {
        if (n > 100000000L)
            return 0;
        n = n * 10L + (long)(*s - '0');
        s++;
        digits++;
    }
    if (digits == 0 || *s != '\0')
        return 0;
    *v = neg ? -n : n;
    return 1;
}

static int find_label(const char *name, long *addr)
{
    int i;

    for (i = 0; i < nlabels; i++) {
        if (strcmp(labels[i].name, name) == 0) {
            *addr = labels[i].addr;
            return 1;
        }
    }
    return 0;
}

/* Returns the line text with leading blanks removed, or NULL for a line
   that carries no instruction */
static const char *content(const char *s)
{
    while (*s == ' ' || *s == '\t')
        s++;
    if (*s == '\0' || *s == ';')
        return NULL;
    return s;
}

/* Pass one: records label addresses and checks mnemonics */
static int pass_one(const char *const *lines, int nlines, long *size, int *errline)
{
    long pc = 0L;
    int i, n;
    const char *s;
    const struct opdef *d;
    char w[MAXNAME];

    nlabels = 0;
    for (i = 0; i < nlines; i++) {
        s = content(lines[i]);
        if (s == NULL)
            continue;
        n = (int)strlen(s);
        if (s[n - 1] == ':') {
            if (nlabels >= MAXLABELS || n - 1 >= MAXNAME) {
                *errline = i + 1;
                return ASM_LABEL;
            }
            memcpy(labels[nlabels].name, s, (size_t)(n - 1));
            labels[nlabels].name[n - 1] = '\0';
            labels[nlabels].addr = pc;
            nlabels++;
            continue;
        }
        split_word(s, w, (int)sizeof w);
        d = find_op(w);
        if (d == NULL) {
            *errline = i + 1;
            return ASM_MNEMONIC;
        }
        pc += op_size(d->kind);
    }
    *size = pc;
    return ASM_OK;
}

static int emit_operand(unsigned char *code, long *pos, int kind,
                        const char *arg, long *value)
{
    unsigned long u;
    long v = 0L;

    if (kind == K_ADDR) {
        if (!parse_num(arg, &v) && !find_label(arg, &v))
            return ASM_LABEL;
        if (v < 0L || v > 65535L)
            return ASM_OPERAND;
        code[*pos] = (unsigned char)((v >> 8) & 0xffL);
        code[*pos + 1] = (unsigned char)(v & 0xffL);
        *pos += 2;
        return ASM_OK;
    }
    if (!parse_num(arg, &v))
        return ASM_OPERAND;
    if (kind == K_SLOT) {
        if (v < 0L || v >= VM_SLOTS)
            return ASM_OPERAND;
        code[*pos] = (unsigned char)v;
        *pos += 1;
        return ASM_OK;
    }
    /* immediate: store the low 32 bits, big endian */
    u = (unsigned long)v & 0xffffffffUL;
    code[*pos] = (unsigned char)((u >> 24) & 0xffUL);
    code[*pos + 1] = (unsigned char)((u >> 16) & 0xffUL);
    code[*pos + 2] = (unsigned char)((u >> 8) & 0xffUL);
    code[*pos + 3] = (unsigned char)(u & 0xffUL);
    *pos += 4;
    *value = v;
    return ASM_OK;
}

/* Pass two: emits the bytes of every instruction */
static int pass_two(const char *const *lines, int nlines, unsigned char *code,
                    long cap, long *len, int *errline)
{
    long pos = 0L, value = 0L;
    int i, rc;
    const char *s, *arg;
    const struct opdef *d;
    char w[MAXNAME];

    for (i = 0; i < nlines; i++) {
        s = content(lines[i]);
        if (s == NULL || s[strlen(s) - 1] == ':')
            continue;
        arg = split_word(s, w, (int)sizeof w);
        d = find_op(w);
        if (pos + op_size(d->kind) > cap) {
            *errline = i + 1;
            return ASM_TOOBIG;
        }
        code[pos++] = (unsigned char)d->code;
        if (d->kind != K_NONE) {
            rc = emit_operand(code, &pos, d->kind, arg, &value);
            if (rc != ASM_OK) {
                *errline = i + 1;
                return rc;
            }
        }
    }
    *len = pos;
    return ASM_OK;
}

int vm_assemble(const char *const *lines, int nlines, unsigned char *code,
                long cap, long *len, int *errline)
{
    long size = 0L;
    int rc;

    rc = pass_one(lines, nlines, &size, errline);
    if (rc != ASM_OK)
        return rc;
    return pass_two(lines, nlines, code, cap, len, errline);
}

const char *asm_errname(int e)
{
    static const char *const names[] = {
        "ok", "unknown mnemonic", "bad or undefined label",
        "bad operand", "program too big"
    };

    if (e < 0 || e > ASM_TOOBIG)
        return "unknown";
    return names[e];
}
