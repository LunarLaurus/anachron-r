/* corpus: a command table of pointers to member functions, run on an accumulator machine and on a derived variant
   exercises: pointers to members, calls through .* on objects, static const tables of pointers to members, a virtual member reached through a member pointer, a derived class overriding it, integer division and remainder by constants
   needs: cxx-early
   bits: 16 32 */
#include <stdio.h>
#include <string.h>

class Machine {
protected:
    long acc;
    long stack[8];
    int sp;
    long mem[16];
public:
    int error;
    Machine();
    virtual ~Machine() {}
    virtual void add(long n);
    void mul(long n);
    void mod(long n);
    void neg(long);
    void push(long);
    void pop(long);
    void store(long slot);
    void load(long slot);
    long value() const { return acc; }
    int depth() const { return sp; }
};

Machine::Machine() : acc(0), sp(0), error(0)
{
    int i;
    for (i = 0; i < 8; i++)
        stack[i] = 0;
    for (i = 0; i < 16; i++)
        mem[i] = 0;
}

void Machine::add(long n)
{
    acc += n;
}

void Machine::mul(long n)
{
    acc *= n;
}

/* A zero divisor is counted as an error instead of being applied. */
void Machine::mod(long n)
{
    if (n == 0) {
        error++;
        return;
    }
    acc %= n;
}

void Machine::neg(long)
{
    acc = -acc;
}

void Machine::push(long)
{
    if (sp == 8) {
        error++;
        return;
    }
    stack[sp++] = acc;
}

void Machine::pop(long)
{
    if (sp == 0) {
        error++;
        return;
    }
    acc = stack[--sp];
}

void Machine::store(long slot)
{
    if (slot < 0 || slot >= 16) {
        error++;
        return;
    }
    mem[slot] = acc;
}

void Machine::load(long slot)
{
    if (slot < 0 || slot >= 16) {
        error++;
        return;
    }
    acc = mem[slot];
}

/* Same interface as Machine, but the total saturates at a ceiling. */
class Clamped : public Machine {
public:
    void add(long n)
    {
        long t = acc + n;
        acc = t > 1000L ? 1000L : t;
    }
};

struct Command {
    const char *name;
    void (Machine::*fn)(long);
    long arg;
};

static const Command program[] = {
    { "add", &Machine::add, 7L },
    { "mul", &Machine::mul, 3L },
    { "push", &Machine::push, 0L },
    { "add", &Machine::add, 100L },
    { "store", &Machine::store, 2L },
    { "mul", &Machine::mul, 5L },
    { "mod", &Machine::mod, 1000L },
    { "push", &Machine::push, 0L },
    { "add", &Machine::add, 9L },
    { "pop", &Machine::pop, 0L },
    { "add", &Machine::add, 40L },
    { "store", &Machine::store, 3L },
    { "load", &Machine::load, 2L },
    { "pop", &Machine::pop, 0L },
    { "neg", &Machine::neg, 0L },
    { "mod", &Machine::mod, 0L },
    { "mul", &Machine::mul, 2L },
    { "pop", &Machine::pop, 0L },
    { "load", &Machine::load, 3L },
    { "mod", &Machine::mod, 97L },
    { "add", &Machine::add, 5000L }
};

static int fails;

static void check(const char *what, long got, long want)
{
    printf("%-22s %ld (want %ld)%s\n", what, got, want, got == want ? "" : "  BAD");
    if (got != want)
        fails++;
}

/* Runs every command through the member pointer; verbose prints the state after each step. */
static int run(Machine &m, int verbose)
{
    int i;
    int n = (int)(sizeof(program) / sizeof(program[0]));
    for (i = 0; i < n; i++) {
        (m.*program[i].fn)(program[i].arg);
        if (verbose)
            printf("%2d %-6s acc %6ld depth %d\n", i + 1, program[i].name, m.value(), m.depth());
    }
    return n;
}

int main()
{
    int n;
    Machine plain;
    Clamped clamp;
    Machine *view;

    n = run(plain, 1);
    check("commands run", n, 21L);
    check("plain final", plain.value(), 5063L);
    check("plain errors", plain.error, 2L);
    check("plain depth", plain.depth(), 0L);

    /* the same table through a base reference reaches the derived override */
    view = &clamp;
    n = run(*view, 0);
    check("clamped final", clamp.value(), 1000L);
    check("clamped errors", clamp.error, 2L);

    printf("failures: %d\n", fails);
    return fails ? 1 : 0;
}
